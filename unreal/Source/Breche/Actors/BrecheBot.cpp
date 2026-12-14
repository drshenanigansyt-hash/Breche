#include "Actors/BrecheBot.h"
#include "Map/BrecheWall.h"
#include "Core/BrecheAssets.h"
#include "Core/BrecheGameMode.h"
#include "Core/BrecheSettings.h"
#include "AIController.h"
#include "Navigation/PathFollowingComponent.h"
#include "NavigationSystem.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"

ABrecheBot::ABrecheBot()
{
	AIControllerClass = AAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::Disabled;  // the match spawns the controller after Setup
	bUseControllerRotationYaw = false;
	GetCharacterMovement()->bOrientRotationToMovement = false;
	GetCharacterMovement()->MaxAcceleration = 1200.f;
}

const ABrecheBot::FSkill& ABrecheBot::SkillData(int32 Level)
{
	static const FSkill T[] = {
		{0.6f, 220.f, 2.2f, 0.12f},
		{0.42f, 340.f, 1.3f, 0.22f},
		{0.28f, 520.f, 0.7f, 0.35f},
	};
	return T[FMath::Clamp(Level, 0, 2)];
}

void ABrecheBot::BeginPlay()
{
	Super::BeginPlay();
	const UBrecheSettings* S = UBrecheSettings::Get();
	if (USkeletalMesh* M = S->OperatorMesh.LoadSynchronous())
	{
		GetMesh()->SetSkeletalMesh(M);
	}
	if (TSubclassOf<UAnimInstance> A = S->OperatorAnimClass.LoadSynchronous())
	{
		GetMesh()->SetAnimInstanceClass(A);
	}
	Look = GetActorForwardVector();
}

AAIController* ABrecheBot::AI() const
{
	return Cast<AAIController>(GetController());
}

void ABrecheBot::Hear(const FVector& Pos)
{
	Heard = Pos;
	HeardAt = Clock();
}

bool ABrecheBot::CanSee(const ABrecheCombatant* C) const
{
	const FVector Eye = EyePosition();
	const FVector To = C->ChestPosition() - Eye;
	const float Dist = To.Size();
	if (Dist > 50.f * BRECHE_M)
	{
		return false;
	}
	if (Dist > 3.5f * BRECHE_M && FVector::DotProduct(To.GetSafeNormal(), Look.GetSafeNormal2D()) < 0.35f)
	{
		return false;
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BrecheSight), false, this);
	Q.AddIgnoredActor(C);
	for (const FVector& P : {C->EyePosition(), C->ChestPosition()})
	{
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, P, ECC_Sight, Q))
		{
			return true;
		}
	}
	return false;
}

void ABrecheBot::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!Game || !bAlive)
	{
		return;
	}
	if (!BusyAction.IsNone() && BusyLeft > 0.f)
	{
		BusyLeft -= Dt;
		if (BusyLeft <= 0.f)
		{
			FinishBusy();
		}
	}
	Think -= Dt;
	if (Think <= 0.f)
	{
		Think = FMath::FRandRange(0.18f, 0.3f);
		Decide();
	}
	const bool bFighting = Combat(Dt);
	if (bFighting)
	{
		if (AAIController* C = AI())
		{
			C->StopMovement();
		}
		bCrouching = bCrouchPeek;
	}
	else
	{
		const FVector V = GetVelocity();
		if (V.Size2D() > 10.f)
		{
			const FVector Flat = V.GetSafeNormal2D();
			Look = FMath::Lerp(Look, Flat, FMath::Min(Dt * 8.f, 1.f)).GetSafeNormal();
		}
		else
		{
			IdleScan(Dt);
		}
	}
	FaceLook();
}

void ABrecheBot::FaceLook()
{
	const FVector Flat = Look.GetSafeNormal2D();
	if (!Flat.IsNearlyZero())
	{
		SetActorRotation(FRotator(0, Flat.Rotation().Yaw, 0));
	}
	AimPitch = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Look.Z, -1.f, 1.f)));
}

void ABrecheBot::Decide()
{
	ScanEnemies();
	if (Game->Phase == EBrechePhase::Prep)
	{
		if (Side == EBrecheSide::Defense && DoPrepTasks())
		{
			return;
		}
		if (Side == EBrecheSide::Defense && !bHasGoal)
		{
			// Defenders spread around the objective.
			UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
			FNavLocation Out;
			HoldPoint = Game->ObjectivePoint();
			if (Nav && Nav->GetRandomReachablePointInRadius(HoldPoint, 600.f, Out))
			{
				HoldPoint = Out.Location;
			}
			Go(HoldPoint);
		}
		return;
	}
	if (Game->Phase != EBrechePhase::Action)
	{
		return;
	}
	if (Target.IsValid())
	{
		return;
	}
	// A recent noise draws them; otherwise attackers push, defenders hold.
	if (Clock() - HeardAt < 6.f && (Side == EBrecheSide::Attack || FVector::Dist(Heard, HoldPoint) < 12.f * BRECHE_M))
	{
		if (!bHasGoal || FVector::Dist(Goal, Heard) > 200.f || IsStalled())
		{
			Go(Heard);
		}
		return;
	}
	if (Side == EBrecheSide::Attack)
	{
		const FVector Obj = Game->ObjectivePoint();
		if (!bHasGoal || FVector::Dist(Goal, Obj) > 300.f || IsStalled())
		{
			Go(Obj + FVector(FMath::FRandRange(-250.f, 250.f), FMath::FRandRange(-250.f, 250.f), 0));
		}
	}
	else if (FVector::Dist(GetActorLocation(), HoldPoint) > 150.f && (!bHasGoal || FVector::Dist(Goal, HoldPoint) > 50.f || IsStalled()))
	{
		Go(HoldPoint);
	}
}

void ABrecheBot::Go(const FVector& P)
{
	// A random point near the objective can fall inside furniture or a wall: snap it onto the navmesh,
	// since MoveToLocation's own projection only looks a few centimetres around it.
	FVector Dest = P;
	if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		FNavLocation Out;
		if (Nav->ProjectPointToNavigation(P, Out, FVector(250.f, 250.f, 300.f)))
		{
			Dest = Out.Location;
		}
	}
	Goal = P;
	bHasGoal = true;
	if (AAIController* C = AI())
	{
		// Without a path, forget the goal so the next Decide() tries again instead of standing still.
		bHasGoal = C->MoveToLocation(Dest, 50.f, true, true, true, true) != EPathFollowingRequestResult::Failed;
	}
}

bool ABrecheBot::IsStalled() const
{
	// Combat stops the movement; once the fight is over the goal is unchanged, so nothing would restart it.
	const AAIController* C = AI();
	return bHasGoal && (!C || C->GetMoveStatus() != EPathFollowingStatus::Moving)
		&& FVector::Dist2D(GetActorLocation(), Goal) > 150.f;
}

void ABrecheBot::ScanEnemies()
{
	ABrecheCombatant* Best = nullptr;
	float BestD = 1e9f;
	if (Game->Phase != EBrechePhase::Prep)
	{
		for (ABrecheCombatant* C : Game->AliveOf(OtherSide(Side)))
		{
			if (CanSee(C))
			{
				const float D = FVector::Dist(GetActorLocation(), C->GetActorLocation());
				if (D < BestD)
				{
					BestD = D;
					Best = C;
				}
			}
		}
	}
	if (Best != Target.Get())
	{
		Target = Best;
		TargetSince = Clock();
		Reaction = SkillData(Skill).Reaction * FMath::FRandRange(0.8f, 1.3f);
		Burst = 0;
		bCrouchPeek = FMath::FRand() < 0.3f;
	}
	if (Best)
	{
		Game->Spot(Best, 1.5f);
	}
}

bool ABrecheBot::Combat(float Dt)
{
	ABrecheCombatant* T = Target.Get();
	if (!T || !T->bAlive)
	{
		Target.Reset();
		bCrouching = false;
		return false;
	}
	const FSkill& S = SkillData(Skill);
	const FVector Eye = EyePosition();
	const FVector AimPoint = FMath::FRand() < S.Head ? T->EyePosition() : T->ChestPosition();
	const FVector Want = (AimPoint - Eye).GetSafeNormal();
	const float Angle = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Look, Want), -1.f, 1.f)));
	if (Angle > 0.01f)
	{
		const float MaxTurn = S.Turn * Dt;
		Look = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Look, Want), FMath::Min(MaxTurn / Angle, 1.f)).RotateVector(Look).GetSafeNormal();
	}
	FBrecheWeapon& W = Weapon();
	if (W.Ammo <= 0)
	{
		if (!W.Reloading())
		{
			if (!W.StartReload() && Current == 0)
			{
				SwitchWeapon(1);
			}
			else
			{
				BrecheAssets::Play3D(this, "reload", GetActorLocation() + FVector(0, 0, 50.f), -6.f, 18.f);
			}
		}
		return true;
	}
	const float Off = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Look, Want), -1.f, 1.f)));
	if (Clock() - TargetSince < Reaction || Off > 7.f || Game->Phase == EBrechePhase::Prep)
	{
		return true;
	}
	BurstPause -= Dt;
	if (BurstPause > 0.f)
	{
		return true;
	}
	if (W.CanFire())
	{
		const float Spread = (W.Data->AdsSpread + S.Error + W.Bloom * 0.5f) * (1.f + Suppression * 1.2f) * (bArmWound ? 1.3f : 1.f);
		Fire(Eye, Look, Spread);
		Burst += 1;
		const int32 BurstLen = W.Data->bAuto ? 4 : 1;
		if (Burst >= BurstLen)
		{
			Burst = 0;
			BurstPause = W.Data->bAuto ? FMath::FRandRange(0.12f, 0.3f) : FMath::FRandRange(0.2f, 0.45f);
		}
	}
	return true;
}

void ABrecheBot::IdleScan(float Dt)
{
	if (Clock() - HeardAt < 3.f)
	{
		const FVector To = (Heard - EyePosition()).GetSafeNormal();
		Look = FMath::Lerp(Look, To, FMath::Min(Dt * 4.f, 1.f)).GetSafeNormal();
		return;
	}
	// Standing still: sweep the view slowly left and right.
	IdleLook += Dt * 0.6f;
	const FVector Base = bHasGoal && Side == EBrecheSide::Defense
		? (Game->ObjectivePoint() - GetActorLocation()).GetSafeNormal2D() * -1.f
		: GetActorForwardVector();
	Look = FRotator(0, FMath::Sin(IdleLook) * 50.f, 0).RotateVector(Base.IsNearlyZero() ? GetActorForwardVector() : Base);
}

void ABrecheBot::OnSuppressed(float Amount, const FVector& At)
{
	for (ABrecheCombatant* C : Game->AliveOf(OtherSide(Side)))
	{
		if (C->Weapon().SinceShot < 0.05f)
		{
			Hear(C->GetActorLocation());
			break;
		}
	}
	if (Target.IsValid())
	{
		Reaction += Amount * 0.25f;
	}
	if (Suppression > 0.5f && FMath::FRand() < 0.4f)
	{
		bCrouchPeek = true;
	}
}

void ABrecheBot::OnDamaged(float Amount, ABrecheCombatant* Attacker)
{
	if (Attacker && !Target.IsValid())
	{
		Hear(Attacker->GetActorLocation());
		Look = (Attacker->GetActorLocation() - GetActorLocation()).GetSafeNormal();
	}
}

bool ABrecheBot::DoPrepTasks()
{
	if (!BusyAction.IsNone())
	{
		return true;
	}
	const int32 S = static_cast<int32>(Side);
	while (Tasks.Num() && (!Tasks[0].Wall.IsValid() || !Tasks[0].Wall->CanReinforce() || Game->Reinforcements[S] <= 0))
	{
		Tasks.RemoveAt(0);
	}
	if (!Tasks.Num())
	{
		return false;
	}
	const FReinforceTask& T = Tasks[0];
	const FVector P = GetActorLocation();
	// MoveToLocation stops within its acceptance radius plus the capsule: about 85 cm from the point.
	if (FVector::Dist2D(P, T.Stand) > 110.f || FMath::Abs(P.Z - GetSimpleCollisionHalfHeight() - T.Stand.Z) > 150.f)
	{
		AAIController* C = AI();
		const bool bMoving = C && C->GetMoveStatus() == EPathFollowingStatus::Moving;
		if (!bHasGoal || FVector::Dist(Goal, T.Stand) > 40.f || !bMoving)
		{
			// A stand point the bot cannot reach is given up after a few tries.
			if (bHasGoal && FVector::Dist(Goal, T.Stand) <= 40.f && ++TaskTries > 3)
			{
				Tasks.RemoveAt(0);
				TaskTries = 0;
				bHasGoal = false;
				return true;
			}
			Go(T.Stand);
		}
		return true;
	}
	TaskTries = 0;
	ABrecheWall* W = T.Wall.Get();
	Look = W->Kind == EBrecheWallKind::Floor
		? FVector(0.01f, 0.f, -1.f).GetSafeNormal()
		: (W->FromPanel(FVector(W->WidthM * 0.5f, 1.2f, 0.f)) - EyePosition()).GetSafeNormal();
	if (AAIController* C = AI())
	{
		C->StopMovement();
	}
	bHasGoal = false;
	UE_LOG(LogTemp, Display, TEXT("BRECHE %s reinforces %s"), *GetName(), *W->GetName());
	BusyAction = "reinforce";
	BusyLeft = OpId == "rempart" ? 1.5f : 3.f;
	return true;
}

void ABrecheBot::FinishBusy()
{
	const FName Kind = BusyAction;
	BusyAction = NAME_None;
	BusyLeft = 0.f;
	if (Kind == "reinforce" && Tasks.Num())
	{
		const int32 S = static_cast<int32>(Side);
		ABrecheWall* W = Tasks[0].Wall.Get();
		if (W && W->CanReinforce() && Game->Reinforcements[S] > 0)
		{
			Game->Reinforcements[S] -= 1;
			W->Reinforce(Tasks[0].Stand);
		}
		Tasks.RemoveAt(0);
	}
}
