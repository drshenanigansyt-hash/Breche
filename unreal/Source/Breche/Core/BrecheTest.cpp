#include "Core/BrecheTest.h"
#include "UI/BrecheMenus.h"
#include "Data/BrecheCatalog.h"
#include "Core/BrecheGameMode.h"
#include "Core/BrecheMouseLook.h"
#include "Core/BrecheSettings.h"
#include "GameFramework/PlayerInput.h"
#include "Actors/BrechePlayer.h"
#include "Actors/BrecheBot.h"
#include "Actors/BrecheDoor.h"
#include "Map/BrecheWall.h"
#include "NavigationSystem.h"
#include "NavigationPath.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/HUD.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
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
	bShowcase = FParse::Param(FCommandLine::Get(), TEXT("BrecheShowcase"));
	bMenuTest = FParse::Param(FCommandLine::Get(), TEXT("BrecheMenus"));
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

void UBrecheTest::Shot(const FString& Name, bool bUI)
{
	if (ShotDir.IsEmpty())
	{
		return;
	}
	FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, Name + TEXT(".png")), bUI, false);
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
		if (*It == Except || It->IsBroken() || (bClosed && It->IsOpen()))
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
	if (bShowcase)
	{
		TickShowcase(Real);
		return;
	}
	if (bMenuTest)
	{
		if (Real > Limit)
		{
			Report(TEXT("menus_time"), false, TEXT("time limit"));
			Finish();
		}
		TickMenus();
		return;
	}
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
			AttackBots += Cast<ABrecheBot>(C) && C->Side == EBrecheSide::Attack ? 1 : 0;
		}
		else if (Cast<ABrecheBot>(C) && FVector::Dist2D(StartPos[C], C->GetActorLocation()) > 200.f && !Movers.Contains(C))
		{
			Movers.Add(C);
			AttackMovers += C->Side == EBrecheSide::Attack ? 1 : 0;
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
	case 0:  // exercise round reset on an isolated door, then verify the actual player spawn
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FTransform Isolated(FVector(0, 0, -50000.f));
		ABrecheDoor* Door = W->SpawnActor<ABrecheDoor>(ABrecheDoor::StaticClass(), Isolated, Params);
		bool bRestored = false;
		if (Door)
		{
			Door->bStartOpen = true;
			Door->Health = 0.f;
			Door->BreakApart();
			const bool bDisabled = Door->IsBroken() && !Door->GetActorEnableCollision();
			Door->RestoreForRound();
			const bool bReopened = !Door->IsBroken() && Door->GetActorEnableCollision() &&
				Door->IsOpen() && FMath::IsNearlyEqual(Door->Health, 100.f);
			Door->bStartOpen = false;
			Door->RestoreForRound();
			bRestored = bDisabled && bReopened && !Door->IsOpen();
			Door->Destroy();
		}
		Report(TEXT("door_restore"), bRestored, TEXT("broken leaves return with their authored open state"));
		// Check the shortcut without shortening the preparation of this test match.
		const EBrechePhase SavedPhase = G->Phase;
		const float SavedTime = G->PhaseLeft;
		G->Phase = EBrechePhase::Action;
		G->PhaseLeft = 12.f;
		const bool bIgnoredInAction = !G->ShortenPreparation() && FMath::IsNearlyEqual(G->PhaseLeft, 12.f);
		G->Phase = EBrechePhase::Prep;
		const bool bShortened = G->ShortenPreparation() && FMath::IsNearlyEqual(G->PhaseLeft, 3.f);
		const bool bNoRepeat = !G->ShortenPreparation();
		G->Phase = SavedPhase;
		G->PhaseLeft = SavedTime;
		Report(TEXT("prep_shortcut"), bIgnoredInAction && bShortened && bNoRepeat, TEXT("three-second countdown in preparation only"));
		StepAt = GameTime + 1.f;
		Step = 1;
		break;
	}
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
		Step = 40;
		break;
	}
	case 40:  // a wall: a bullet goes through and cracks it, a breach opens a way for people and paths
	{
		ABrecheWall* Panel = nullptr;
		for (TActorIterator<ABrecheWall> It(GetWorld()); It; ++It)
		{
			if (It->Kind == EBrecheWallKind::Wall && It->Openings.Num() == 0 && It->WidthM >= 1.9f && It->IntactRatio() >= 1.f && !It->IsReinforced()
				&& (!Panel || It->WidthM > Panel->WidthM))
			{
				Panel = *It;
			}
		}
		if (!Panel || !Player)
		{
			Report(TEXT("wall_bullet"), false, TEXT("no interior wall without openings"));
			Report(TEXT("wall_breach"), false, TEXT("no interior wall without openings"));
			StepAt = GameTime + 8.f;
			Step = 5;
			break;
		}
		TestWall = Panel;
		const float Mid = Panel->WidthM * 0.5f;
		auto HpSum = [Panel]() { float S = 0.f; for (const float H : Panel->CellHp()) { S += FMath::Max(H, 0.f); } return S; };
		const float Before = HpSum();
		const FVector Hit = Panel->FromPanel(FVector(Mid, 1.6, 0));
		const FVector End = Player->ShootRay(Hit - Panel->Front() * 150.f, Panel->Front(), 40.f, 1.f, 30.f);
		const float Past = FVector::DotProduct(End - Hit, Panel->Front());
		Report(TEXT("wall_bullet"), Past > 50.f && HpSum() < Before, FString::Printf(TEXT("%s: bullet ends %.0f cm past the wall, cell hp %.1f -> %.1f"), *Panel->GetName(), Past, Before, HpSum()));
		// Path between the two sides before the breach (around by a door, or none).
		NavA = Panel->FromPanel(FVector(Mid, 0.05, 1.0));
		NavB = Panel->FromPanel(FVector(Mid, 0.05, -1.0));
		UNavigationPath* Path = UNavigationSystemV1::FindPathToLocationSynchronously(GetWorld(), NavA, NavB);
		PathBefore = Path && Path->IsValid() && !Path->IsPartial() ? Path->GetPathLength() : -1.f;
		Removed = Panel->Cut(Panel->FromPanel(FVector(Mid, 1.0, 0)), 0.5f, 1.0f);
		StepAt = GameTime + 8.f;  // the dynamic navmesh rebuilds the tiles around the hole
		Step = 41;
		break;
	}
	case 41:
	{
		ABrecheWall* Panel = TestWall.Get();
		if (!Panel)
		{
			Report(TEXT("wall_breach"), false, TEXT("wall gone"));
		}
		else
		{
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(BrecheTestWall), true);
			const FVector Up(0, 0, 100.f);
			const bool bBlocked = GetWorld()->LineTraceSingleByChannel(Hit, NavA + Up, NavB + Up, ECC_Pawn, Params) && Hit.GetActor() == Panel;
			UNavigationPath* Path = UNavigationSystemV1::FindPathToLocationSynchronously(GetWorld(), NavA, NavB);
			const float After = Path && Path->IsValid() && !Path->IsPartial() ? Path->GetPathLength() : -1.f;
			const bool bShorter = After > 0.f && (PathBefore < 0.f || After < PathBefore * 0.8f);
			UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
			FNavLocation OnNav;
			const FVector Hole = Panel->FromPanel(FVector(Panel->WidthM * 0.5, 0.05, 0.0));
			const bool bHoleOnNav = Nav && Nav->ProjectPointToNavigation(Hole, OnNav, FVector(20.f, 20.f, 60.f));
			if (!ShotDir.IsEmpty())
			{
				// Three-quarter view of the breach from the front side, at eye height (taken next step).
				const FVector Center = Panel->FromPanel(FVector(Panel->WidthM * 0.5, 1.0, 0.0));
				ViewFrom(Panel->FromPanel(FVector(Panel->WidthM * 0.5 + 1.2, 1.6, 2.2)), Center);
			}
			Report(TEXT("wall_breach"), Removed >= 20 && !bBlocked && bShorter,
				FString::Printf(TEXT("%s: %d cells cut, walk-through ray %s, path %.0f -> %.0f cm (hole on navmesh %d, build running %d)"), *Panel->GetName(), Removed,
					bBlocked ? TEXT("blocked") : TEXT("clear"), PathBefore, After, bHoleOnNav, Nav && Nav->IsNavigationBuildInProgress()));
		}
		StepAt = GameTime + 1.f;
		Step = 42;
		break;
	}
	case 42:
		if (!ShotDir.IsEmpty())
		{
			Shot(TEXT("wall_breach"));
		}
		StepAt = GameTime + 7.f;
		Step = ShotDir.IsEmpty() ? 5 : 43;
		break;
	case 43:  // a wall reinforced by the bots, seen from the defenders' side (the metal)
	{
		ABrecheWall* Best = nullptr;
		for (TActorIterator<ABrecheWall> It(GetWorld()); It; ++It)
		{
			if (It->IsReinforced() && It->Kind != EBrecheWallKind::Floor && (!Best || It->WidthM > Best->WidthM))
			{
				Best = *It;
			}
		}
		if (Best)
		{
			const float S = Best->GetMetalSide();
			ViewFrom(Best->FromPanel(FVector(Best->WidthM * 0.5f + 0.6f, 1.6f, 2.2f * S)), Best->FromPanel(FVector(Best->WidthM * 0.5f, 1.3f, 0.f)));
		}
		StepAt = GameTime + 1.f;
		Step = Best ? 44 : 5;
		break;
	}
	case 44:
		Shot(TEXT("wall_reinforced"));
		StepAt = GameTime + 2.f;
		Step = 5;
		break;
	case 5:  // bots moved and shot
	{
		{
			int32 Done = 0;
			for (TActorIterator<ABrecheWall> It(GetWorld()); It; ++It)
			{
				Done += It->IsReinforced() ? 1 : 0;
			}
			const int32 Left = G->Reinforcements[static_cast<int32>(EBrecheSide::Defense)];
			Report(TEXT("reinforce"), Done >= 1 && Done + Left == G->ReinforcementsAtStart,
				FString::Printf(TEXT("%d walls reinforced, %d of %d left"), Done, Left, G->ReinforcementsAtStart));
		}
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
	case 99:  // the showcase views are taken: quit without the match checks
		UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TEST done showcase"));
		bActive = false;
		FPlatformMisc::RequestExit(false, TEXT("BrecheTest"));
		break;
	default:
		break;
	}
	if (Real > Limit)
	{
		Finish();
	}
}

namespace
{
	// tests/runner.gd MAP_SHOTS: name, eye, target (Godot metres).
	struct FMapShot { const TCHAR* Name; FVector Eye; FVector Target; };
	const FMapShot MapShots[] = {
		{TEXT("exterieur_rue"), {26.0, 9.0, 34.0}, {9.0, 2.5, 8.0}},
		{TEXT("exterieur_jardin"), {-6.0, 7.0, -14.0}, {10.0, 2.0, 6.0}},
		{TEXT("salon"), {7.2, 1.7, 13.2}, {2.0, 1.0, 8.0}},
		{TEXT("cuisine"), {7.0, 1.7, 6.0}, {1.0, 1.0, 1.0}},
		{TEXT("cuisine_evier"), {2.6, 1.7, 5.6}, {6.4, 1.0, 0.4}},
		{TEXT("bureau"), {6.5, 4.8, 3.0}, {0.5, 4.0, 5.2}},
		{TEXT("hall_escalier"), {8.8, 1.7, 13.0}, {13.0, 2.0, 9.5}},
		{TEXT("chambre"), {7.0, 4.9, 13.0}, {2.0, 3.6, 8.0}},
		{TEXT("garage"), {15.0, 1.8, 13.0}, {18.0, 0.8, 7.0}},
		{TEXT("salle_de_bain"), {14.5, 4.9, 5.6}, {19.0, 3.4, 1.0}},
		{TEXT("chambre_rideaux"), {5.5, 4.8, 9.0}, {3.2, 4.2, 14.0}},
	};

	FVector FromGodot(const FVector& P)
	{
		return FVector(P.X, P.Z, P.Y) * 100.0;
	}
}

void UBrecheTest::TickShowcase(float Real)
{
	UWorld* W = GetWorld();
	ABrecheGameMode* G = Cast<ABrecheGameMode>(W->GetAuthGameMode());
	for (ABrecheCombatant* C : G->Combatants)
	{
		if (C && !C->IsHidden())
		{
			C->SetActorHiddenInGame(true);
			C->SetActorTickEnabled(false);
		}
	}
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0))
	{
		if (PC->MyHUD)
		{
			PC->MyHUD->bShowHUD = false;
		}
	}
	const double Now = FPlatformTime::Seconds();
	if (Now < ShowcaseAt)
	{
		return;
	}
	if (ShowcaseShot >= 0 && !bShowcaseTaken)
	{
		// The screenshot is read at the end of this frame: the camera stays put until the next tick.
		Shot(FString(TEXT("ue_")) + MapShots[ShowcaseShot].Name);
		bShowcaseTaken = true;
		ShowcaseAt = Now + 0.5;
		return;
	}
	bShowcaseTaken = false;
	ShowcaseShot += 1;
	if (ShowcaseShot >= int32(UE_ARRAY_COUNT(MapShots)))
	{
		Report(TEXT("showcase"), true, FString::Printf(TEXT("%d views"), ShowcaseShot));
		bShowcase = false;
		Step = 99;
		StepAt = GameTime + 2.f;  // let the last screenshot be written
		return;
	}
	const FMapShot& S = MapShots[ShowcaseShot];
	ViewFrom(FromGodot(S.Eye), FromGodot(S.Target));
	if (Camera.IsValid())
	{
		// Godot's 80 degree vertical field of view, as a horizontal one at 16:9.
		Camera->GetCameraComponent()->SetFieldOfView(112.3f);
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	}
	// Lumen and the eye adaptation settle on a new view in a few seconds.
	ShowcaseAt = Now + (ShowcaseShot == 0 ? 12.0 : 5.0);
}

void UBrecheTest::Finish()
{
	if (!bActive)
	{
		return;
	}
	ABrecheGameMode* G = Cast<ABrecheGameMode>(GetWorld()->GetAuthGameMode());
	if (!bMenuTest)
	{
		Report(TEXT("bots_see"), bSawEnemy, TEXT("no bot saw an enemy"));
		// Attackers must go and get the site; defenders may hold their room.
		Report(TEXT("bots_move"), AttackMovers * 2 >= AttackBots, FString::Printf(TEXT("%d of %d attacking bots and %d of %d defending bots (all rounds) moved more than 2 m from their start"),
			AttackMovers, AttackBots, Movers.Num() - AttackMovers, BotCount - AttackBots));
		int32 Shots = 0;
		for (ABrecheCombatant* C : G->Combatants) { Shots += C ? C->ShotsFired : 0; }
		Report(TEXT("bots_shoot"), Shots > 0, FString::Printf(TEXT("%d shots"), Shots));
		Report(TEXT("ragdoll"), Ragdolls > 0 && Ragdolls == DeadChecked, FString::Printf(TEXT("%d of %d dead went limp"), Ragdolls, DeadChecked));
		Report(TEXT("rounds"), G && G->Round >= FirstRound + 2, FString::Printf(TEXT("round %d, score %d-%d"), G ? G->Round : 0, G ? G->ScoreAttack : 0, G ? G->ScoreDefense : 0));
		Report(TEXT("door_bot"), BotDoorOpens > 0, TEXT("no door opened in front of a bot"));
	}
	int32 Fails = 0;
	for (const TPair<FString, bool>& R : Results) { Fails += R.Value ? 0 : 1; }
	UE_LOG(LogBrecheTest, Display, TEXT("BRECHE_TEST done %d checks, %d failed, %.0f s real, %.0f s game"), Results.Num(), Fails, FPlatformTime::Seconds() - Started, GameTime);
	bActive = false;
	FPlatformMisc::RequestExit(false, TEXT("BrecheTest"));
}

// The menus, with -BrecheMenus: every screen, two rounds started from the operator screen, pause, the end
// of the match and the way back to the home screen. Each check reads the screen the menus show.
void UBrecheTest::TickMenus()
{
	ABrecheGameMode* G = Cast<ABrecheGameMode>(GetWorld()->GetAuthGameMode());
	FBrecheMenus* M = G->Menus.Get();
	if (!M || GameTime < StepAt)
	{
		return;
	}
	auto KillDefenders = [G]()
	{
		for (ABrecheCombatant* C : G->AliveOf(EBrecheSide::Defense))
		{
			C->Die(G->Player, false);
		}
	};
	auto Ready = [G, M]()
	{
		const FOperatorData& Op = BrecheCatalog::Operator(BrecheCatalog::Roster(G->NextRoundSide())[0]);
		G->ChooseOperator(Op.Id, Op.Primaries[0]);
		M->Hide();
		G->BeginRound();
	};
	StepAt = GameTime + 1.5f;
	switch (Step)
	{
	case 0:
		StepAt = GameTime + 3.f;  // the first frames: shaders, the camera turn
		Step = 1;
		break;
	case 1:
		Report(TEXT("menu_main"), M->IsShown() && M->Screen() == "main" && !G->Player, FString::Printf(TEXT("screen %s"), *M->Screen().ToString()));
		Shot(TEXT("menu_main"), true);
		Step = 101;
		break;
	case 101:
		M->ShowOptions([M]() { M->ShowMain(); });
		Step = 2;
		break;
	case 2:
		Report(TEXT("menu_options"), M->Screen() == "options", M->Screen().ToString());
		Shot(TEXT("menu_options"), true);
		Step = 102;
		break;
	case 102:
		M->ShowControls([M]() { M->ShowMain(); });
		Step = 3;
		break;
	case 3:
		Shot(TEXT("menu_controls"), true);
		Step = 103;
		break;
	case 103:
		G->MenuStartMatch(EBrecheSide::Attack, 1);
		Step = 4;
		break;
	case 4:
		Report(TEXT("menu_select"), M->Screen() == "select" && G->Phase == EBrechePhase::Select && !G->Player,
			FString::Printf(TEXT("screen %s, round %d"), *M->Screen().ToString(), G->Round));
		Shot(TEXT("menu_select"), true);
		Step = 104;
		break;
	case 104:
		Ready();
		StepAt = GameTime + 3.f;
		Step = 5;
		break;
	case 5:
		Report(TEXT("menu_round"), G->Player && G->Phase == EBrechePhase::Prep && !M->IsShown(),
			FString::Printf(TEXT("player %d, phase %d, menu shown %d"), G->Player != nullptr, int32(G->Phase), M->IsShown()));
		Shot(TEXT("menu_hud"), true);
		{
			ABrechePlayer* P = G->Player;
			APlayerController* PC = P ? Cast<APlayerController>(P->GetController()) : nullptr;
			bool bAxisGain = PC && PC->PlayerInput;
			for (const FKey& Key : {EKeys::MouseX, EKeys::MouseY, EKeys::Mouse2D})
			{
				FInputAxisProperties Axis;
				bAxisGain = bAxisGain && PC->PlayerInput->GetAxisProperties(Key, Axis)
					&& FMath::IsNearlyEqual(Axis.Sensitivity, 1.f) && FMath::IsNearlyZero(Axis.DeadZone);
			}
			bool bTurnGain = false;
			if (PC)
			{
				UBrecheSettings* Settings = GetMutableDefault<UBrecheSettings>();
				const float PriorSensitivity = Settings->MouseSensitivity;
				const FRotator PriorRotation = PC->GetControlRotation();
				Settings->MouseSensitivity = BrecheMouseLook::MaxSensitivity;
				P->Look(FInputActionValue(FVector2D(100.f, 0.f)));
				const float Turn = FRotator::NormalizeAxis(PC->GetControlRotation().Yaw - PriorRotation.Yaw);
				bTurnGain = FMath::IsNearlyEqual(Turn, 100.f * BrecheMouseLook::HipDegreesPerCount(BrecheMouseLook::MaxSensitivity), 0.01f);
				Settings->MouseSensitivity = PriorSensitivity;
				PC->SetControlRotation(PriorRotation);
			}
			Report(TEXT("menu_mouse"), bAxisGain && bTurnGain, FString::Printf(TEXT("raw axes=%d maximum gain=%d"), bAxisGain, bTurnGain));
		}
		Step = 105;
		break;
	case 105:
		G->TogglePause();
		Step = 6;
		break;
	case 6:
		Report(TEXT("menu_pause"), UGameplayStatics::IsGamePaused(G) && M->Screen() == "pause", M->Screen().ToString());
		Shot(TEXT("menu_pause"), true);
		Step = 106;
		break;
	case 106:
		G->TogglePause();  // what Échap does while paused
		Report(TEXT("menu_resume"), !UGameplayStatics::IsGamePaused(G) && !M->IsShown(), FString::Printf(TEXT("paused %d, menu shown %d"), UGameplayStatics::IsGamePaused(G), M->IsShown()));
		if (ABrechePlayer* P = G->Player)
		{
			P->Die(nullptr, false);
			const TArray<ABrecheCombatant*> Mates = G->AliveOf(P->Side);
			const bool bStartsAtFirst = Mates.Num() >= 2 && P->GetSpectateTarget() == Mates[0];
			P->CycleSpectateTarget(-1);
			const bool bWrapsBack = Mates.Num() >= 2 && P->GetSpectateTarget() == Mates.Last();
			P->CycleSpectateTarget(1);
			const bool bWrapsForward = bStartsAtFirst && P->GetSpectateTarget() == Mates[0];
			if (bWrapsForward)
			{
				Mates[0]->Die(nullptr, false);
				P->UpdateSpectatorView();
			}
			const bool bSwitchesOnDeath = bWrapsForward && P->GetSpectateTarget() == Mates[1];
			const bool bArmsHidden = !P->Arms->IsVisible() && !P->ArmsGun->IsVisible();
			Report(TEXT("menu_spectate"), bStartsAtFirst && bWrapsBack && bWrapsForward && bSwitchesOnDeath && bArmsHidden,
				FString::Printf(TEXT("start=%d back=%d forward=%d switch=%d arms=%d"),
					bStartsAtFirst, bWrapsBack, bWrapsForward, bSwitchesOnDeath, bArmsHidden));
		}
		else
		{
			Report(TEXT("menu_spectate"), false, TEXT("no player"));
		}
		Shot(TEXT("menu_spectate"), true);
		Step = 206;
		break;
	case 206:
		KillDefenders();
		StepAt = GameTime + 8.f;
		Step = 7;
		break;
	case 7:
		Report(TEXT("menu_next_round"), M->Screen() == "select" && G->Round == 1 && G->TeamScore[0] == 1 && G->Stats.Num() == 10,
			FString::Printf(TEXT("screen %s, round %d, score %d-%d, %d players in the table"), *M->Screen().ToString(), G->Round, G->TeamScore[0], G->TeamScore[1], G->Stats.Num()));
		Shot(TEXT("menu_select2"), true);
		Step = 107;
		break;
	case 107:
		G->TeamScore[0] = 3;  // one more round and the match is won
		Ready();
		StepAt = GameTime + 2.f;
		Step = 8;
		break;
	case 8:
		Report(TEXT("menu_spectate_reset"), G->Player && G->Player->bAlive && !G->Player->GetSpectateTarget()
			&& G->Player->Arms->IsVisible() && G->Player->ArmsGun->IsVisible(), TEXT("new pawn in first person"));
		KillDefenders();
		StepAt = GameTime + 8.f;
		Step = 9;
		break;
	case 9:
		Report(TEXT("menu_over"), M->Screen() == "over" && G->Phase == EBrechePhase::MatchEnd,
			FString::Printf(TEXT("screen %s, score %d-%d"), *M->Screen().ToString(), G->TeamScore[0], G->TeamScore[1]));
		Shot(TEXT("menu_over"), true);
		Step = 109;
		break;
	case 109:
		G->QuitToMenu();
		Step = 10;
		break;
	case 10:
		Report(TEXT("menu_quit"), M->Screen() == "main" && G->Combatants.Num() == 0 && !UGameplayStatics::IsGamePaused(G),
			FString::Printf(TEXT("screen %s, %d combatants"), *M->Screen().ToString(), G->Combatants.Num()));
		Finish();
		Step = 11;
		break;
	default:
		break;
	}
}
