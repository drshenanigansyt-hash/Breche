#include "Core/BrecheTest.h"
#include "Core/BrecheGameMode.h"
#include "Actors/BrechePlayer.h"
#include "Actors/BrecheBot.h"
#include "Actors/BrecheDoor.h"
#include "Camera/CameraActor.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "EngineUtils.h"
#include "UnrealClient.h"
#include "Misc/CommandLine.h"
#include "HAL/PlatformMisc.h"
#include "InputKeyEventArgs.h"

DEFINE_LOG_CATEGORY_STATIC(LogBrecheTest, Log, All);

bool UBrecheTest::ShouldCreateSubsystem(UObject* Outer) const
{
	return FParse::Param(FCommandLine::Get(), TEXT("BrecheTest")) && Super::ShouldCreateSubsystem(Outer);
}

void UBrecheTest::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (!InWorld.IsGameWorld() || !Cast<ABrecheGameMode>(InWorld.GetAuthGameMode()))
	{
		return;
	}
	bActive = true;
	Started = FPlatformTime::Seconds();
	FParse::Value(FCommandLine::Get(), TEXT("BrecheShots="), ShotDir);
	FParse::Value(FCommandLine::Get(), TEXT("BrecheSeconds="), Limit);
	UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TEST start, shots: %s"), ShotDir.IsEmpty() ? TEXT("no") : *ShotDir);
}

void UBrecheTest::Report(const FString& Name, bool bOk, const FString& Detail)
{
	if (Results.Contains(Name))
	{
		return;
	}
	Results.Add(Name, bOk);
	UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TEST %s %s %s"), *Name, bOk ? TEXT("OK") : TEXT("FAIL"), *Detail);
}

void UBrecheTest::Shot(const FString& Name)
{
	if (ShotDir.IsEmpty())
	{
		return;
	}
	FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, Name + TEXT(".png")), false, false);
	UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TEST shot %s"), *Name);
}

void UBrecheTest::ViewFrom(const FVector& Eye, const FVector& Target)
{
	UWorld* W = GetWorld();
	if (!Camera.IsValid())
	{
		Camera = W->SpawnActor<ACameraActor>(Eye, FRotator::ZeroRotator);
	}
	Camera->SetActorLocationAndRotation(Eye, (Target - Eye).Rotation());
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0))
	{
		PC->SetViewTarget(Camera.Get());
	}
}

void UBrecheTest::ViewPlayer()
{
	UWorld* W = GetWorld();
	APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0);
	ABrecheGameMode* G = Cast<ABrecheGameMode>(W->GetAuthGameMode());
	if (PC && G && G->Player)
	{
		PC->SetViewTarget(G->Player);
	}
}

ABrecheDoor* UBrecheTest::NearestDoor(const FVector& P, bool bClosed, ABrecheDoor* Except) const
{
	ABrecheDoor* Best = nullptr;
	float BestD = TNumericLimits<float>::Max();
	for (TActorIterator<ABrecheDoor> It(GetWorld()); It; ++It)
	{
		if (*It == Except || (bClosed && It->IsOpen()))
		{
			continue;
		}
		const float D = FVector::Dist(It->Center(), P);
		if (D < BestD)
		{
			BestD = D;
			Best = *It;
		}
	}
	return Best;
}

void UBrecheTest::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	ABrecheGameMode* G = Cast<ABrecheGameMode>(W->GetAuthGameMode());
	if (!G)
	{
		return;
	}
	GameTime += Dt;
	const float Real = float(FPlatformTime::Seconds() - Started);
	ABrechePlayer* Player = G->Player;

	if (RagdollBody.IsValid() && RagdollShotAt > 0.f && GameTime >= RagdollShotAt)
	{
		const FVector At = RagdollBody->GetMesh()->GetBoneLocation("hips");
		ViewFrom(At + FVector(-70.f, -50.f, 170.f), At);  // close and from above: stays in the room
		Shot(TEXT("ragdoll"));
		RagdollShotAt = -1.f;
	}

	// Trace of the first seconds (where everyone is, how fast they go).
	if (GameTime < 3.f && FMath::FloorToInt((GameTime - Dt) * 4.f) != FMath::FloorToInt(GameTime * 4.f))
	{
		for (ABrecheCombatant* C : G->Combatants)
		{
			if (C)
			{
				UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TRACE %.2f %s %s v=%s alive=%d"), GameTime, *C->DisplayName, *C->GetActorLocation().ToCompactString(), *C->GetVelocity().ToCompactString(), C->bAlive);
			}
		}
	}

	// Continuous checks.
	for (ABrecheCombatant* C : G->Combatants)
	{
		if (!C)
		{
			continue;
		}
		if (!StartPos.Contains(C))
		{
			StartPos.Add(C, C->GetActorLocation());
			BotCount += Cast<ABrecheBot>(C) ? 1 : 0;
		}
		else if (Cast<ABrecheBot>(C) && FVector::Dist2D(StartPos[C], C->GetActorLocation()) > 200.f)
		{
			Movers.Add(C);
		}
		const ABrecheBot* Bot = Cast<ABrecheBot>(C);
		if (Bot && C->bAlive && !bSawEnemy)
		{
			for (ABrecheCombatant* E : G->Combatants)
			{
				if (E && E->bAlive && E->Side != C->Side && Bot->CanSee(E))
				{
					bSawEnemy = true;
					Report(TEXT("bots_see"), true, FString::Printf(TEXT("%s sees %s at %.0f m"), *C->DisplayName, *E->DisplayName, FVector::Dist(C->GetActorLocation(), E->GetActorLocation()) / 100.f));
					break;
				}
			}
		}
		if (!C->bAlive && !RagdollChecked.Contains(C))
		{
			RagdollChecked.Add(C);
			DeadChecked += 1;
			const bool bLimp = C->GetMesh() && C->GetMesh()->IsSimulatingPhysics();
			Ragdolls += bLimp ? 1 : 0;
			if (bLimp && Ragdolls == 1)
			{
				// Physics takes over on the next frames: look a little later, once the body has fallen.
				RagdollBody = C;
				RagdollShotAt = GameTime + 1.5f;
			}
		}
	}
	for (TActorIterator<ABrecheDoor> It(W); It; ++It)
	{
		bool& Was = DoorWasOpen.FindOrAdd(*It, It->IsOpen());
		if (It->IsOpen() && !Was && *It != TestDoor.Get())
		{
			bool bBotNear = false;
			for (ABrecheCombatant* C : G->Combatants)
			{
				bBotNear |= C && Cast<ABrecheBot>(C) && FVector::Dist2D(C->GetActorLocation(), It->Center()) < 200.f;
			}
			if (bBotNear)
			{
				BotDoorOpens += 1;
				Report(TEXT("door_bot"), true, FString::Printf(TEXT("%s opened in front of a bot"), *It->GetName()));
			}
		}
		Was = It->IsOpen();
	}

	// Scripted steps, in game seconds.
	if (GameTime < StepAt)
	{
		return;
	}
	switch (Step)
	{
	case 0:  // spawn
		StepAt = GameTime + 1.f;
		Step = 1;
		break;
	case 1:
	{
		const bool bOk = Player && Player->bAlive && Player->Side == G->PlayerSide;
		Report(TEXT("spawn"), bOk, Player ? FString::Printf(TEXT("%s at %s, %d combatants, round %d"), *Player->OpId.ToString(), *Player->GetActorLocation().ToCompactString(), G->Combatants.Num(), G->Round) : TEXT("no player"));
		FirstRound = G->Round;
		ViewPlayer();
		Shot(TEXT("spawn"));
		StepAt = GameTime + 0.5f;
		Step = 2;
		break;
	}
	case 2:  // a door opened with F: the player is put in front of the nearest closed door
	{
		ABrecheDoor* D = Player ? NearestDoor(Player->GetActorLocation(), true) : nullptr;
		TestDoor = D;
		if (!D)
		{
			Report(TEXT("door_f"), false, TEXT("no closed door"));
			Step = 4;
			break;
		}
		// The doorway's normal is the door's right vector; stand on the side the player came from.
		FVector N = D->GetActorRightVector();
		if (FVector::DotProduct(Player->GetActorLocation() - D->Center(), N) < 0.f)
		{
			N = -N;
		}
		const FVector Stand = D->Center() + N * 110.f;
		Player->SetActorLocation(FVector(Stand.X, Stand.Y, D->GetActorLocation().Z + 95.f), false, nullptr, ETeleportType::TeleportPhysics);
		if (APlayerController* PC = Cast<APlayerController>(Player->GetController()))
		{
			PC->SetControlRotation((D->Center() - Player->EyePosition()).Rotation());
		}
		ViewPlayer();
		StepAt = GameTime + 0.4f;
		Step = 3;
		break;
	}
	case 3:
	{
		ABrecheDoor* D = TestDoor.Get();
		APlayerController* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
		if (PC && D)
		{
			// The door must be closed and aimed at by the player before F, so a bot cannot pass this check.
			DoorAimed = !D->IsOpen() && Player->InteractTargetActor() == D;
			if (!D->IsOpen())
			{
				PC->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::F, IE_Pressed, 1.f));
				PC->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::F, IE_Released, 0.f));
			}
		}
		StepAt = GameTime + 1.f;
		Step = 30;
		break;
	}
	case 30:
	{
		ABrecheDoor* D = TestDoor.Get();
		Report(TEXT("door_f"), D && D->IsOpen() && DoorAimed, D ? FString::Printf(TEXT("%s, closed and aimed at before F: %d, open after: %d"), *D->GetName(), DoorAimed, D->IsOpen()) : TEXT("door gone"));
		Shot(TEXT("door_open"));
		Step = 4;
		break;
	}
	case 4:  // a bullet through a closed door
	{
		ABrecheDoor* D = Player ? NearestDoor(Player->GetActorLocation(), true, TestDoor.Get()) : nullptr;
		if (!D || !Player)
		{
			Report(TEXT("door_bullet"), false, TEXT("no other closed door"));
		}
		else
		{
			const FVector N = D->GetActorRightVector();
			const FVector From = D->Center() - N * 150.f;
			const float Before = D->Health;
			const FVector End = Player->ShootRay(From, N, 40.f, 1.f, 30.f);
			const float Past = FVector::DotProduct(End - D->Center(), N);
			Report(TEXT("door_bullet"), Past > 50.f && D->Health < Before, FString::Printf(TEXT("%s: bullet ends %.0f cm past the leaf, door health %.0f -> %.0f"), *D->GetName(), Past, Before, D->Health));
		}
		StepAt = GameTime + 8.f;
		Step = 5;
		break;
	}
	case 5:  // bots moved and shot
	{
		// Overview of the house from above the street.
		FVector Mid = FVector::ZeroVector;
		for (ABrecheCombatant* C : G->Combatants) { Mid += C ? C->GetActorLocation() : FVector::ZeroVector; }
		Mid /= FMath::Max(G->Combatants.Num(), 1);
		ViewFrom(Mid + FVector(-1600.f, 1400.f, 1300.f), Mid);
		Shot(TEXT("overview"));
		// Fast forward: the rest of the match.
		UGameplayStatics::SetGlobalTimeDilation(W, 4.f);
		Step = 6;
		StepAt = GameTime + 1.f;
		break;
	}
	case 6:
	{
		// A close look at a living bot once, for the model and its animation.
		for (ABrecheCombatant* C : G->Combatants)
		{
			if (Cast<ABrecheBot>(C) && C->bAlive)
			{
				const FVector At = C->GetActorLocation() + FVector(0, 0, 20.f);
				ViewFrom(At + C->GetActorForwardVector() * 260.f + FVector(0, 0, 40.f), At);
				Shot(TEXT("bot"));
				break;
			}
		}
		Step = 7;
		StepAt = GameTime + 1.f;
		break;
	}
	case 7:
	{
		int32 Shots = 0;
		for (ABrecheCombatant* C : G->Combatants) { Shots += C ? C->ShotsFired : 0; }
		if (Shots > 0)
		{
			Report(TEXT("bots_shoot"), true, FString::Printf(TEXT("%d shots fired by round %d"), Shots, G->Round));
		}
		if (G->Round >= FirstRound + 2 || G->Phase == EBrechePhase::MatchEnd)
		{
			Report(TEXT("rounds"), true, FString::Printf(TEXT("round %d, score %d-%d, last: %s"), G->Round, G->ScoreAttack, G->ScoreDefense, *G->LastRoundText));
		}
		if (Results.Contains(TEXT("rounds")) && Results.Contains(TEXT("bots_shoot")) && Ragdolls > 0 && RagdollShotAt < 0.f)
		{
			Finish();
		}
		StepAt = GameTime + 0.5f;
		break;
	}
	default:
		break;
	}
	if (Real > Limit)
	{
		Finish();
	}
}

void UBrecheTest::Finish()
{
	if (!bActive)
	{
		return;
	}
	ABrecheGameMode* G = Cast<ABrecheGameMode>(GetWorld()->GetAuthGameMode());
	Report(TEXT("bots_see"), bSawEnemy, TEXT("no bot saw an enemy"));
	Report(TEXT("bots_move"), Movers.Num() * 2 >= BotCount, FString::Printf(TEXT("%d of %d bots (all rounds) moved more than 2 m from their start"), Movers.Num(), BotCount));
	int32 Shots = 0;
	for (ABrecheCombatant* C : G->Combatants) { Shots += C ? C->ShotsFired : 0; }
	Report(TEXT("bots_shoot"), Shots > 0, FString::Printf(TEXT("%d shots"), Shots));
	Report(TEXT("ragdoll"), Ragdolls > 0 && Ragdolls == DeadChecked, FString::Printf(TEXT("%d of %d dead went limp"), Ragdolls, DeadChecked));
	Report(TEXT("rounds"), G && G->Round >= FirstRound + 2, FString::Printf(TEXT("round %d, score %d-%d"), G ? G->Round : 0, G ? G->ScoreAttack : 0, G ? G->ScoreDefense : 0));
	Report(TEXT("door_bot"), BotDoorOpens > 0, TEXT("no door opened in front of a bot"));
	int32 Fails = 0;
	for (const TPair<FString, bool>& R : Results) { Fails += R.Value ? 0 : 1; }
	UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TEST done %d checks, %d failed, %.0f s real, %.0f s game"), Results.Num(), Fails, FPlatformTime::Seconds() - Started, GameTime);
	bActive = false;
	FPlatformMisc::RequestExit(false, TEXT("BrecheTest"));
}
