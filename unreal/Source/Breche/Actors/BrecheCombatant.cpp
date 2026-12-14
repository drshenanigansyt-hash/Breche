#include "Actors/BrecheCombatant.h"
#include "Actors/BrecheBulletTarget.h"
#include "Core/BrecheAssets.h"
#include "Core/BrecheGameMode.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
	const FName HeadTag("Head");
	const FName BodyTag("Body");
}

ABrecheCombatant::ABrecheCombatant()
{
	PrimaryActorTick.bCanEverTick = true;
	UCapsuleComponent* Cap = GetCapsuleComponent();
	Cap->InitCapsuleSize(30.f, 90.f);
	// Bullets hit the hitboxes, never the movement capsule.
	Cap->SetCollisionResponseToChannel(ECC_Bullet, ECR_Ignore);
	Cap->SetCollisionResponseToChannel(ECC_Sight, ECR_Ignore);

	BodyHitbox = CreateDefaultSubobject<UCapsuleComponent>("BodyHitbox");
	BodyHitbox->SetupAttachment(Cap);
	BodyHitbox->InitCapsuleSize(28.f, 70.f);
	BodyHitbox->SetCollisionProfileName("BrecheHitbox");
	BodyHitbox->ComponentTags.Add(BodyTag);
	BodyHitbox->SetGenerateOverlapEvents(false);

	HeadHitbox = CreateDefaultSubobject<USphereComponent>("HeadHitbox");
	HeadHitbox->SetupAttachment(Cap);
	HeadHitbox->InitSphereRadius(15.f);
	HeadHitbox->SetCollisionProfileName("BrecheHitbox");
	HeadHitbox->ComponentTags.Add(HeadTag);
	HeadHitbox->SetGenerateOverlapEvents(false);

	USkeletalMeshComponent* Body = GetMesh();
	// operator.glb: feet at the origin, facing +X once imported (Codex rotates it on import if needed).
	Body->SetRelativeLocation(FVector(0, 0, -90.f));
	Body->SetCollisionProfileName("NoCollision");
	Body->SetCollisionResponseToChannel(ECC_Bullet, ECR_Ignore);

	GunMesh = CreateDefaultSubobject<UStaticMeshComponent>("GunMesh");
	GunMesh->SetupAttachment(Body, "weapon");
	GunMesh->SetRelativeRotation(BrecheGunToBone);
	GunMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->GravityScale = 1.8f;  // 18 m/s², as in Godot
	Move->MaxStepHeight = 40.f;
	Move->SetWalkableFloorAngle(50.f);
	Move->NavAgentProps.bCanCrouch = true;
	Move->bOrientRotationToMovement = false;
	Move->BrakingDecelerationWalking = 1100.f;
	Move->MaxAcceleration = 850.f;
	Move->AirControl = 0.15f;
	PushProps();
}

void ABrecheCombatant::Setup(ABrecheGameMode* InGame, EBrecheSide InSide, FName InOp, FName Primary, const FString& InName)
{
	Game = InGame;
	Side = InSide;
	OpId = InOp;
	Op = &BrecheCatalog::Operator(InOp);
	DisplayName = InName;
	MaxHealth = BrecheCatalog::HealthFor(Op->Armor);
	Health = MaxHealth;
	Weapons.Reset();
	Weapons.Emplace(Primary);
	Weapons.Emplace(Op->Secondaries[0]);
	Current = 0;
	Gadgets.Reset();
	Gadgets.Add(Op->Unique, Op->UniqueCount);
	Gadgets.FindOrAdd(Op->Extra) += Op->ExtraCount;
	OnWeaponChanged();
	ApplyTint(GetMesh());
}

FLinearColor ABrecheCombatant::SuitColor(EBrecheSide InSide)
{
	// The Godot colours are sRGB.
	const FLinearColor C = InSide == EBrecheSide::Attack ? FLinearColor(0.45f, 0.42f, 0.32f) : FLinearColor(0.2f, 0.25f, 0.34f);
	return FLinearColor::FromSRGBColor(C.ToFColor(false));
}

void ABrecheCombatant::ApplyTint(UMeshComponent* Target) const
{
	if (!Target)
	{
		return;
	}
	const FLinearColor Suit = SuitColor(Side);
	const FLinearColor Main = Suit * 0.55f;  // suit.darkened(0.45)
	const FLinearColor Accent = Op ? FLinearColor::FromSRGBColor(Op->Color.ToFColor(false)) : Suit;
	const TArray<FName> Slots = Target->GetMaterialSlotNames();
	for (int32 I = 0; I < Slots.Num(); ++I)
	{
		const FString S = Slots[I].ToString();
		const FLinearColor* C = S.StartsWith(TEXT("Tint_Main")) ? &Main : S.StartsWith(TEXT("Tint_Accent")) ? &Accent : S.StartsWith(TEXT("Tint_Suit")) ? &Suit : nullptr;
		if (C)
		{
			if (UMaterialInstanceDynamic* M = Target->CreateDynamicMaterialInstance(I))
			{
				M->SetVectorParameterValue("Color", *C);
			}
		}
	}
}

float ABrecheCombatant::Clock() const
{
	return Game ? Game->Clock : 0.f;
}

FVector ABrecheCombatant::EyePosition() const
{
	const FVector Feet = GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	return Feet + GetActorRightVector() * Lean * 32.f + FVector(0, 0, EyeHeight());
}

FVector ABrecheCombatant::ChestPosition() const
{
	const FVector Feet = GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	return Feet + GetActorRightVector() * Lean * 15.f + FVector(0, 0, EyeHeight() - 45.f);
}

float ABrecheCombatant::MoveSpeed() const
{
	float S = BaseSpeed * BrecheCatalog::SpeedFor(Op ? Op->Speed : 2);
	if (bCrouching) S *= 0.5f;
	if (bAiming) S *= 0.7f;
	if (Clock() < SlowedUntil) S *= 0.35f;
	if (bLegWound) S *= 0.82f;
	if (!BusyAction.IsNone()) S = 0.f;
	return S * BRECHE_M;
}

void ABrecheCombatant::Tick(float Dt)
{
	Super::Tick(Dt);
	UpdateBody(Dt);
}

void ABrecheCombatant::UpdateBody(float Dt)
{
	for (FBrecheWeapon& W : Weapons)
	{
		W.Tick(Dt);
	}
	// The capsule keeps its centre; crouching lowers the eye and the hitboxes, not the collision.
	const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float Eye = EyeHeight();
	HeadHitbox->SetRelativeLocation(FVector(0, Lean * 32.f, Eye + 2.f - Half));
	const float BodyHalf = (Eye - 15.f) * 0.5f;
	BodyHitbox->SetCapsuleHalfHeight(BodyHalf);
	BodyHitbox->SetRelativeLocation(FVector(0, Lean * 12.f, BodyHalf - Half));
	Suppression = FMath::Max(Suppression - Dt * 0.45f, 0.f);
	GetCharacterMovement()->MaxWalkSpeed = MoveSpeed();
	if (bAlive)
	{
		Footsteps(Dt);
	}
}

void ABrecheCombatant::Footsteps(float Dt)
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (Move->IsFalling())
	{
		FallSpeed = FMath::Max(FallSpeed, -GetVelocity().Z / BRECHE_M);
		return;
	}
	const float Speed = GetVelocity().Size2D() / BRECHE_M;
	if (Speed < 0.6f)
	{
		StepTimer = FMath::Min(StepTimer, 0.12f);
		return;
	}
	const float Stride = bCrouching ? 0.8f : (Speed > 4.5f ? 1.55f : 1.25f);
	StepTimer -= Dt;
	if (StepTimer > 0.f)
	{
		return;
	}
	StepTimer = Stride / Speed;
	const float Vol = bCrouching ? -14.f : (Speed > 4.5f ? 3.f : 0.f);
	const FName Surface = Game ? Game->SurfaceAt(GetActorLocation()) : FName("wood");
	BrecheAssets::Play3D(this, *FString::Printf(TEXT("step_%s"), *Surface.ToString()), GetActorLocation(),
		Vol + (bIsPlayer ? -10.f : -4.f), 26.f, FMath::FRandRange(0.92f, 1.08f));
	if (Game)
	{
		Game->MakeNoise(GetActorLocation(), bCrouching ? 3.f : (Speed > 4.5f ? 14.f : 9.f), this);
	}
}

void ABrecheCombatant::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);
	if (FallSpeed > 3.5f && bAlive)
	{
		BrecheAssets::Play3D(this, "land", GetActorLocation(), (bIsPlayer ? -8.f : -2.f) + FMath::Min(FallSpeed - 3.5f, 6.f), 28.f);
		if (Game)
		{
			Game->MakeNoise(GetActorLocation(), 12.f, this);
		}
		OnLanded(FallSpeed);
	}
	FallSpeed = 0.f;
}

void ABrecheCombatant::PushProps()
{
	// Characters shove the loose props they walk into: CharacterMovement does it when
	// bEnablePhysicsInteraction is on (default), with this push.
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bEnablePhysicsInteraction = true;
	Move->PushForceFactor = 40000.f;
	Move->bPushForceScaledToMass = false;
}

void ABrecheCombatant::Suppress(float Amount, const FVector& At)
{
	Suppression = FMath::Min(Suppression + Amount, 1.f);
	OnSuppressed(Amount, At);
}

EHitZone ABrecheCombatant::HitZone(const FVector& P, bool bHead) const
{
	if (bHead)
	{
		return EHitZone::Head;
	}
	const FVector Feet = GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	const FVector Local = GetActorTransform().InverseTransformVectorNoScale(P - Feet);
	if (Local.Z < EyeHeight() * 0.55f)
	{
		return EHitZone::Leg;
	}
	if (FMath::Abs(Local.Y - Lean * 12.f) > 19.f)
	{
		return EHitZone::Arm;
	}
	return EHitZone::Torso;
}

void ABrecheCombatant::AddIgnores(FCollisionQueryParams& Params) const
{
	Params.AddIgnoredActor(this);
}

TArray<FVector> ABrecheCombatant::Fire(const FVector& Origin, const FVector& Dir, float Spread)
{
	FBrecheWeapon& W = Weapon();
	W.Ammo -= 1;
	ShotsFired += 1;
	W.Cooldown = 60.f / W.Data->Rpm;
	W.Bloom = FMath::Min(W.Bloom + 0.35f, 2.5f);
	TArray<FVector> Ends;
	for (int32 I = 0; I < W.Data->Pellets; ++I)
	{
		Ends.Add(ShootRay(Origin, SpreadDir(Dir, Spread), W.Data->Damage, W.Data->WallDamage, W.Data->Range));
	}
	BrecheAssets::Play3D(this, W.Data->Sound, Origin, bIsPlayer ? -3.f : 0.f, 120.f);
	// The shot's echo: a short slap off the walls indoors, a long roll outside heard far away.
	const bool bInside = Game && Game->IsInside(Origin);
	BrecheAssets::Play3D(this, bInside ? "tail_in" : "tail_out", Origin, bInside ? -6.f : -3.f, bInside ? 60.f : 220.f);
	if (Game)
	{
		Game->MakeNoise(Origin, 40.f, this);
	}
	SuppressNear(Origin, Ends);
	if (!bIsPlayer && GunMesh->GetStaticMesh() && GunMesh->DoesSocketExist("Muzzle"))
	{
		BrecheAssets::Effect(this, *FString::Printf(TEXT("muzzle_%s"), *W.Id.ToString()), GunMesh->GetSocketLocation("Muzzle"), GunMesh->GetSocketRotation("Muzzle"));
	}
	return Ends;
}

void ABrecheCombatant::SuppressNear(const FVector& Origin, const TArray<FVector>& Ends)
{
	if (!Game)
	{
		return;
	}
	for (ABrecheCombatant* C : Game->Combatants)
	{
		if (!C || C == this || !C->bAlive || C->Side == Side)
		{
			continue;
		}
		const FVector Head = C->EyePosition();
		float Best = 1e9f;
		FVector At = FVector::ZeroVector;
		for (const FVector& E : Ends)
		{
			const FVector P = FMath::ClosestPointOnSegment(Head, Origin, E);
			const float D = FVector::Dist(P, Head);
			if (D < Best)
			{
				Best = D;
				At = P;
			}
		}
		if (Best < 180.f && FVector::Dist(Origin, At) > 250.f)
		{
			C->Suppress((180.f - Best) / 180.f * 0.32f, At);
		}
	}
}

FVector ABrecheCombatant::SpreadDir(const FVector& Dir, float Degrees)
{
	if (Degrees <= 0.f)
	{
		return Dir;
	}
	const float R = FMath::DegreesToRadians(Degrees) * FMath::Sqrt(FMath::FRand());
	const float A = FMath::FRand() * UE_TWO_PI;
	FVector Right = FVector::CrossProduct(Dir, FVector::UpVector);
	if (Right.Size() < 0.01f)
	{
		Right = FVector::RightVector;
	}
	Right.Normalize();
	const FVector Up = FVector::CrossProduct(Right, Dir).GetSafeNormal();
	return (Dir + (Right * FMath::Cos(A) + Up * FMath::Sin(A)) * FMath::Tan(R)).GetSafeNormal();
}

FVector ABrecheCombatant::ShootRay(const FVector& Origin, const FVector& Dir, float Damage, float WallDamage, float FalloffM)
{
	UWorld* World = GetWorld();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BrecheBullet), false);
	AddIgnores(Params);
	FVector From = Origin;
	float Dmg = Damage;
	const float Reach = 150.f * BRECHE_M;
	for (int32 I = 0; I < 5; ++I)
	{
		FHitResult Hit;
		if (!World->LineTraceSingleByChannel(Hit, From, From + Dir * Reach, ECC_Bullet, Params))
		{
			return From + Dir * Reach;
		}
		const FVector Pos = Hit.ImpactPoint;
		UPrimitiveComponent* Comp = Hit.GetComponent();
		AActor* Actor = Hit.GetActor();

		// An operator's head or body.
		if (ABrecheCombatant* Target = Cast<ABrecheCombatant>(Actor); Target && Comp && (Comp == Target->HeadHitbox || Comp == Target->BodyHitbox))
		{
			if (Target->Side == Side || !Target->bAlive)
			{
				Params.AddIgnoredActor(Target);
				From = Pos;
				continue;
			}
			const bool bHead = Comp == Target->HeadHitbox;
			const float DistM = FVector::Dist(Origin, Pos) / BRECHE_M;
			float Mult = DistM <= FalloffM ? 1.f : FMath::Max(0.55f, 1.f - (DistM - FalloffM) / FalloffM * 0.45f);
			const EHitZone Zone = Target->HitZone(Pos, bHead);
			Mult *= Zone == EHitZone::Leg ? 0.75f : (Zone == EHitZone::Arm ? 0.85f : 1.f);
			if (Dmg * Mult >= 15.f)
			{
				Target->bLegWound |= Zone == EHitZone::Leg;
				Target->bArmWound |= Zone == EHitZone::Arm;
			}
			Target->TakeHit(Dmg * Mult, this, bHead, Dir, Pos);
			BrecheAssets::Effect(this, "blood", Pos, (-Dir).Rotation());
			if (bIsPlayer && Game)
			{
				Game->PlayerHitMarker(bHead);
			}
			return Pos;
		}

		// Doors, walls, barricades, gadgets: they decide whether the bullet carries on.
		if (Actor && Actor->Implements<UBrecheBulletTarget>())
		{
			if (Cast<IBrecheBulletTarget>(Actor)->BulletHit(Hit, Dir, Dmg, WallDamage, this))
			{
				Params.AddIgnoredActor(Actor);
				From = Pos;
				Dmg *= 0.75f;
				continue;
			}
			return Pos;
		}

		// A loose prop takes the push.
		if (Comp && Comp->IsSimulatingPhysics())
		{
			Comp->AddImpulseAtLocation(Dir * FMath::Clamp(Dmg * 0.05f, 0.8f, 4.f) * BRECHE_M, Pos);
			BrecheAssets::BulletHole(this, "wood", Pos, Hit.ImpactNormal, Comp);
			BrecheAssets::Effect(this, "impact_wood", Pos, Hit.ImpactNormal.Rotation());
			BrecheAssets::Play3D(this, "prop_hit", Pos, -6.f, 25.f);
			return Pos;
		}

		// Anything else: the floor's surface for floors, plaster otherwise.
		FName Kind = "plaster";
		if (Hit.ImpactNormal.Z > 0.7f && Game)
		{
			const FName S = Game->SurfaceAt(Pos);
			Kind = S == "wood" ? FName("wood") : S == "tile" ? FName("tile") : S == "concrete" ? FName("masonry") : S == "grass" ? FName("earth") : FName("plaster");
		}
		BrecheAssets::Effect(this, *FString::Printf(TEXT("impact_%s"), *Kind.ToString()), Pos, Hit.ImpactNormal.Rotation());
		if (Kind != "earth")
		{
			BrecheAssets::BulletHole(this, Kind, Pos, Hit.ImpactNormal, Comp && Comp->Mobility == EComponentMobility::Movable ? Comp : nullptr);
		}
		return Pos;
	}
	return From;
}

void ABrecheCombatant::TakeHit(float Amount, ABrecheCombatant* Attacker, bool bHeadshot, const FVector& Dir, const FVector& At)
{
	if (!bAlive)
	{
		return;
	}
	if (Attacker && Attacker != this && Attacker->Side == Side)
	{
		return;
	}
	if (bHeadshot)
	{
		Amount = 999.f;
	}
	Health -= Amount;
	LastHitDir = Dir;
	LastHitPos = At;
	bHasLastHitPos = true;
	OnDamaged(Amount, Attacker);
	if (Health <= 0.f)
	{
		Die(Attacker, bHeadshot);
	}
}

void ABrecheCombatant::Die(ABrecheCombatant* Killer, bool bHeadshot)
{
	if (!bAlive)
	{
		return;
	}
	bAlive = false;
	Health = 0.f;
	BusyAction = NAME_None;
	Deaths += 1;
	if (Killer && Killer != this)
	{
		Killer->Kills += 1;
		Killer->Score += 100;
	}
	BodyHitbox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HeadHitbox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	const FVector DeathVelocity = GetVelocity();
	GetCharacterMovement()->DisableMovement();
	GetCharacterMovement()->StopMovementImmediately();

	// The body goes limp and takes the hit's push (operator physics asset, bones as in CharacterVisual.RAGDOLL).
	USkeletalMeshComponent* Body = GetMesh();
	if (Body->GetSkeletalMeshAsset() && Body->GetPhysicsAsset())
	{
		Body->SetCollisionProfileName("Ragdoll");
		Body->SetCollisionResponseToChannel(ECC_Bullet, ECR_Ignore);
		// Keep world contacts, but don't let characters, other corpses, or loose items launch bodies.
		Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);
		for (const auto& Setup : Body->GetPhysicsAsset()->SkeletalBodySetups)
		{
			if (Setup)
			{
				if (FBodyInstance* Instance = Body->GetBodyInstance(Setup->BoneName))
				{
					// Animation can leave limbs intersecting the floor or a wall when simulation starts.
					Instance->SetMaxDepenetrationVelocity(120.f);
				}
			}
		}

		Body->SetAllBodiesSimulatePhysics(true);
		Body->SetSimulatePhysics(true);
		const FVector HitNudge = LastHitDir.GetSafeNormal2D() * 45.f;
		FVector FallVelocity = (DeathVelocity * 0.3f + HitNudge).GetClampedToMaxSize2D(140.f);
		FallVelocity.Z = FMath::Clamp(DeathVelocity.Z, -300.f, 0.f);
		Body->SetAllPhysicsLinearVelocity(FallVelocity, false);
		Body->SetAllPhysicsAngularVelocityInRadians(FVector::ZeroVector, false);
		Body->WakeAllRigidBodies();
	}
	// The gun falls out of the hand.
	if (GunMesh->GetStaticMesh())
	{
		GunMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		GunMesh->SetCollisionProfileName("PhysicsActor");
		GunMesh->SetCollisionResponseToChannel(ECC_Bullet, ECR_Ignore);
		GunMesh->SetSimulatePhysics(true);
	}
	BrecheAssets::Play3D(this, "death", GetActorLocation() + FVector(0, 0, 50.f), -2.f, 30.f);
	const FVector FallAt = GetActorLocation();
	FTimerHandle H;
	TWeakObjectPtr<ABrecheCombatant> Self(this);
	GetWorldTimerManager().SetTimer(H, [Self, FallAt]
	{
		if (Self.IsValid())
		{
			BrecheAssets::Play3D(Self.Get(), "body_fall", FallAt, -3.f, 25.f);
		}
	}, 0.45f, false);
	OnDied.Broadcast(this, Killer, bHeadshot);
}

void ABrecheCombatant::Melee()
{
	const FVector From = EyePosition();
	const FVector Dir = AimDirection();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BrecheMelee), false);
	AddIgnores(Params);
	FHitResult Hit;
	BrecheAssets::Play3D(this, "swing", From, -4.f, 15.f);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, From, From + Dir * 170.f, ECC_Bullet, Params))
	{
		return;
	}
	AActor* Actor = Hit.GetActor();
	if (ABrecheCombatant* T = Cast<ABrecheCombatant>(Actor))
	{
		T->TakeHit(55.f, this, false, Dir, Hit.ImpactPoint);
		BrecheAssets::Play3D(this, "melee_hit", Hit.ImpactPoint, 0.f, 25.f);
	}
	else if (Actor && Actor->Implements<UBrecheBulletTarget>())
	{
		Cast<IBrecheBulletTarget>(Actor)->MeleeHit(Hit, Dir, this);
		BrecheAssets::Play3D(this, "melee_hit", Hit.ImpactPoint, 0.f, 30.f);
	}
	else if (UPrimitiveComponent* C = Hit.GetComponent(); C && C->IsSimulatingPhysics())
	{
		C->AddImpulseAtLocation(Dir * 6.f * BRECHE_M, Hit.ImpactPoint);
		BrecheAssets::Play3D(this, "prop_hit", Hit.ImpactPoint, 0.f, 25.f);
	}
	if (Game)
	{
		Game->MakeNoise(Hit.ImpactPoint, 25.f, this);
	}
}

void ABrecheCombatant::SwitchWeapon(int32 I)
{
	if (I == Current || !Weapons.IsValidIndex(I))
	{
		return;
	}
	Weapon().CancelReload();
	Current = I;
	Weapon().Cooldown = 0.45f;
	OnWeaponChanged();
	BrecheAssets::Play3D(this, "equip", GetActorLocation() + FVector(0, 0, 50.f), -8.f, 10.f);
}

void ABrecheCombatant::OnWeaponChanged()
{
	if (Weapons.IsValidIndex(Current))
	{
		GunMesh->SetStaticMesh(BrecheAssets::WeaponMesh(Weapon().Id));
	}
}

bool ABrecheCombatant::UseGadgetCharge(FName Id)
{
	int32* N = Gadgets.Find(Id);
	if (!N || *N <= 0)
	{
		return false;
	}
	*N -= 1;
	return true;
}
