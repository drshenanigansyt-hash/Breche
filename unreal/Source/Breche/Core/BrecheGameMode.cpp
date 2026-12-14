#include "Core/BrecheGameMode.h"
#include "Core/BrecheAssets.h"
#include "Data/BrecheCatalog.h"
#include "Actors/BrechePlayer.h"
#include "Actors/BrecheBot.h"
#include "Actors/BrecheDoor.h"
#include "UI/BrecheHUD.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/PlayerController.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Kismet/GameplayStatics.h"
#include "EngineUtils.h"
#include "NavigationSystem.h"
#include "Map/BrecheWall.h"
#include "UI/BrecheMenus.h"
#include "Camera/CameraActor.h"

ABrecheGameMode::ABrecheGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = nullptr;  // the match spawns the player's operator itself
	HUDClass = ABrecheHUD::StaticClass();
}

APawn* ABrecheGameMode::SpawnDefaultPawnFor_Implementation(AController* NewPlayer, AActor* StartSpot)
{
	return nullptr;
}

void ABrecheGameMode::BeginPlay()
{
	Super::BeginPlay();
	// The navmesh saved in the map can be partial (saved while the editor was still building it):
	// dynamic generation then only rebuilds the areas that change, and the outdoor tiles stay empty,
	// leaving the attackers' spawns off the navmesh. Rebuild it all once the level is loaded.
	if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		if (ANavigationData* Data = Nav->GetDefaultNavDataInstance())
		{
			Data->RebuildAll();
		}
	}
	const TCHAR* Cmd = FCommandLine::Get();
	const bool bAuto = FParse::Param(Cmd, TEXT("BrecheShowcase")) || (FParse::Param(Cmd, TEXT("BrecheTest")) && !FParse::Param(Cmd, TEXT("BrecheMenus")));
	FBrecheMenus::LoadOptions(GetWorld());
	if (bAuto)
	{
		// Tests and showcase: straight into a match as the attacking recruit.
		StartMatch(true, 1);
		return;
	}
	Menus = MakeShared<FBrecheMenus>(this);
	MenuCamera();
	Menus->ShowMain();
}

void ABrecheGameMode::StartMatch(bool bPlayerAttacks, int32 Skill)
{
	PlayerSide = bPlayerAttacks ? EBrecheSide::Attack : EBrecheSide::Defense;
	BotSkill = Skill;
	ScoreAttack = ScoreDefense = 0;
	TeamScore[0] = TeamScore[1] = 0;
	Stats.Reset();
	Round = 0;
	// Fixed names per team for the whole match (Godot's team_names), the player first.
	const TArray<FString>& Names = BrecheCatalog::BotNames();
	for (int32 T = 0; T < 2; ++T)
	{
		TeamNames[T].Reset();
		for (int32 I = 0; I < TeamSize; ++I)
		{
			TeamNames[T].Add(T == 0 && I == 0 ? FString(TEXT("Vous")) : Names[NameCursor++ % Names.Num()]);
		}
	}
	const FOperatorData& Op = BrecheCatalog::Operator(BrecheCatalog::Roster(PlayerSide).Last());
	PlayerOp = Op.Id;
	PlayerPrimary = Op.Primaries[0];
	if (Menus)
	{
		EnterSelect();
		return;
	}
	StartRound();
}

void ABrecheGameMode::ChooseOperator(FName Op, FName Primary)
{
	PlayerOp = Op;
	PlayerPrimary = Primary;
}

TArray<AActor*> ABrecheGameMode::StartsOf(EBrecheSide Side) const
{
	const FName Tag = Side == EBrecheSide::Attack ? FName("Attack") : FName("Defense");
	TArray<AActor*> Out;
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
	{
		if (It->PlayerStartTag == Tag)
		{
			Out.Add(*It);
		}
	}
	return Out;
}

FVector ABrecheGameMode::RandomSpawnPoint(EBrecheSide Side) const
{
	TArray<AActor*> Starts = StartsOf(Side);
	return Starts.Num() ? Starts[FMath::RandHelper(Starts.Num())]->GetActorLocation() : FVector::ZeroVector;
}

FVector ABrecheGameMode::ObjectivePoint() const
{
	TArray<AActor*> Obj;
	UGameplayStatics::GetAllActorsWithTag(GetWorld(), "Objective", Obj);
	if (Obj.Num())
	{
		return Obj[(Round / 2) % Obj.Num()]->GetActorLocation();
	}
	return RandomSpawnPoint(EBrecheSide::Defense);
}

ABrecheCombatant* ABrecheGameMode::SpawnCombatant(TSubclassOf<ABrecheCombatant> Class, EBrecheSide Side, int32 Index)
{
	TArray<AActor*> Starts = StartsOf(Side);
	FTransform Xf = FTransform::Identity;
	if (Starts.Num())
	{
		Xf = Starts[Index % Starts.Num()]->GetActorTransform();
		// Several operators on one start: spread them on a small ring.
		if (Index >= Starts.Num())
		{
			const float A = Index * 1.7f;
			Xf.AddToTranslation(FVector(FMath::Cos(A), FMath::Sin(A), 0) * 90.f);
		}
	}
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	return GetWorld()->SpawnActor<ABrecheCombatant>(Class, Xf, P);
}

void ABrecheGameMode::StartRound()
{
	ClearRound();
	Round += 1;
	// Sides swap after the third round.
	const EBrecheSide Side = Round <= 3 ? PlayerSide : OtherSide(PlayerSide);
	RoundSide = Side;
	bStatsCollected = false;
	if (Round == 4 && !Menus)
	{
		const FOperatorData& Op = BrecheCatalog::Operator(BrecheCatalog::Roster(Side).Last());
		PlayerOp = Op.Id;
		PlayerPrimary = Op.Primaries[0];
	}
	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	Player = Cast<ABrechePlayer>(SpawnCombatant(ABrechePlayer::StaticClass(), Side, 0));
	if (Player)
	{
		Player->Setup(this, Side, PlayerOp, PlayerPrimary, TEXT("Vous"));
		Combatants.Add(Player);
		if (PC)
		{
			PC->Possess(Player);
		}
	}
	for (int32 T = 0; T < 2; ++T)
	{
		const EBrecheSide S = T == 0 ? Side : OtherSide(Side);
		const int32 First = S == Side ? 1 : 0;
		const TArray<FName>& Roster = BrecheCatalog::Roster(S);
		for (int32 I = First; I < TeamSize; ++I)
		{
			ABrecheBot* Bot = Cast<ABrecheBot>(SpawnCombatant(ABrecheBot::StaticClass(), S, I));
			if (!Bot)
			{
				continue;
			}
			const FOperatorData& Op = BrecheCatalog::Operator(Roster[FMath::RandHelper(Roster.Num())]);
			const FName Primary = Op.Primaries[FMath::RandHelper(Op.Primaries.Num())];
			Bot->Skill = BotSkill;
			Bot->Setup(this, S, Op.Id, Primary, TeamNames[T][I]);
			Bot->SpawnDefaultController();
			Combatants.Add(Bot);
		}
	}
	for (ABrecheCombatant* C : Combatants)
	{
		C->OnDied.AddUObject(this, &ABrecheGameMode::OnCombatantDied);
	}
	AssignReinforcements();
	Phase = EBrechePhase::Prep;
	PhaseLeft = PrepTime;
	BrecheAssets::Play2D(this, "round_start", -4.f);
}

void ABrecheGameMode::ClearRound()
{
	CollectStats();
	// Godot builds the house anew each round: every wall, hatch and barricade comes back whole.
	for (TActorIterator<ABrecheWall> It(GetWorld()); It; ++It)
	{
		It->Restore();
	}
	for (ABrecheCombatant* C : Combatants)
	{
		if (IsValid(C))
		{
			if (AController* Ctrl = C->GetController(); Ctrl && !Ctrl->IsPlayerController())
			{
				Ctrl->Destroy();
			}
			C->Destroy();
		}
	}
	Combatants.Reset();
	Player = nullptr;
	for (TActorIterator<ABrecheDoor> It(GetWorld()); It; ++It)
	{
		It->RestoreForRound();
	}
}

bool ABrecheGameMode::ShortenPreparation()
{
	if (Phase != EBrechePhase::Prep || PhaseLeft <= 3.f || IsPaused())
	{
		return false;
	}
	PhaseLeft = 3.f;
	return true;
}

void ABrecheGameMode::Tick(float Dt)
{
	Super::Tick(Dt);
	if (MenuCam && Menus && Menus->IsShown() && !Player)
	{
		// A slow turn around the house behind the menus, as Godot's menu background.
		MenuAngle += Dt * 0.04f;
		const FVector Eye = MenuCenter + FVector(FMath::Cos(MenuAngle) * 2600.f, FMath::Sin(MenuAngle) * 2600.f, 900.f);
		MenuCam->SetActorLocationAndRotation(Eye, (MenuCenter + FVector(0, 0, 250.f) - Eye).Rotation());
	}
	Clock += Dt;
	PhaseLeft -= Dt;
	switch (Phase)
	{
	case EBrechePhase::Prep:
		if (PhaseLeft <= 0.f)
		{
			Phase = EBrechePhase::Action;
			PhaseLeft = ActionTime;
			BrecheAssets::Play2D(this, "round_start", -2.f, 1.2f);
		}
		break;
	case EBrechePhase::Action:
		if (PhaseLeft <= 0.f)
		{
			EndRound(EBrecheSide::Defense, TEXT("Temps écoulé"));
		}
		break;
	case EBrechePhase::RoundEnd:
		if (PhaseLeft <= 0.f)
		{
			if (TeamScore[0] >= RoundsToWin || TeamScore[1] >= RoundsToWin)
			{
				Phase = EBrechePhase::MatchEnd;
				if (Menus)
				{
					CollectStats();
					Menus->ShowMatchOver();
				}
			}
			else if (Menus)
			{
				EnterSelect();
			}
			else
			{
				StartRound();
			}
		}
		break;
	default:
		break;
	}
}

void ABrecheGameMode::EndRound(EBrecheSide Winner, const FString& Why)
{
	if (Phase == EBrechePhase::RoundEnd || Phase == EBrechePhase::MatchEnd)
	{
		return;
	}
	(Winner == EBrecheSide::Attack ? ScoreAttack : ScoreDefense) += 1;
	TeamScore[Winner == RoundSide ? 0 : 1] += 1;
	const EBrecheSide Mine = Player ? Player->Side : PlayerSide;
	LastRoundText = FString::Printf(TEXT("%s : %s"), Winner == Mine ? TEXT("Manche gagnée") : TEXT("Manche perdue"), *Why);
	BrecheAssets::Play2D(this, Winner == Mine ? "round_win" : "round_lose", -2.f);
	Phase = EBrechePhase::RoundEnd;
	PhaseLeft = EndTime;
}

void ABrecheGameMode::OnCombatantDied(ABrecheCombatant* Victim, ABrecheCombatant* Killer, bool bHeadshot)
{
	if (AliveOf(EBrecheSide::Attack).Num() == 0)
	{
		EndRound(EBrecheSide::Defense, TEXT("Attaquants éliminés"));
	}
	else if (AliveOf(EBrecheSide::Defense).Num() == 0)
	{
		EndRound(EBrecheSide::Attack, TEXT("Défenseurs éliminés"));
	}
}

TArray<ABrecheCombatant*> ABrecheGameMode::AliveOf(EBrecheSide Side) const
{
	TArray<ABrecheCombatant*> Out;
	for (ABrecheCombatant* C : Combatants)
	{
		if (IsValid(C) && C->bAlive && C->Side == Side)
		{
			Out.Add(C);
		}
	}
	return Out;
}

void ABrecheGameMode::MakeNoise(const FVector& Pos, float RadiusM, ABrecheCombatant* Source)
{
	for (ABrecheCombatant* C : Combatants)
	{
		ABrecheBot* Bot = Cast<ABrecheBot>(C);
		if (Bot && Bot->bAlive && (!Source || Bot->Side != Source->Side) && FVector::Dist(Bot->GetActorLocation(), Pos) < RadiusM * BRECHE_M)
		{
			Bot->Hear(Pos);
		}
	}
}

void ABrecheGameMode::Spot(ABrecheCombatant* C, float Seconds)
{
	if (C && C->bAlive)
	{
		C->Reveal(Seconds);
	}
}

void ABrecheGameMode::PlayerHitMarker(bool bHead)
{
	HitMarkerUntil = Clock + 0.18f;
	bHitMarkerHead = bHead;
	BrecheAssets::Play2D(this, "hit_marker", bHead ? -2.f : -6.f, bHead ? 1.3f : 1.f);
}

FName ABrecheGameMode::SurfaceAt(const FVector& P) const
{
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BrecheSurface), false);
	Q.bReturnPhysicalMaterial = true;
	if (GetWorld()->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 50.f), P - FVector(0, 0, 200.f), ECC_Sight, Q) && Hit.PhysMaterial.IsValid())
	{
		FString N = Hit.PhysMaterial->GetName();
		N.RemoveFromStart(TEXT("PM_"));
		return FName(*N.ToLower());
	}
	return "concrete";
}

bool ABrecheGameMode::IsInside(const FVector& P) const
{
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BrecheRoof), false);
	return GetWorld()->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 30.f), P + FVector(0, 0, 3000.f), ECC_Sight, Q);
}

void ABrecheGameMode::AssignReinforcements()
{
	const int32 Def = static_cast<int32>(EBrecheSide::Defense);
	Reinforcements[0] = 0;
	Reinforcements[Def] = 10;
	TArray<ABrecheBot*> Defenders;
	for (ABrecheCombatant* C : Combatants)
	{
		if (!C || C->Side != EBrecheSide::Defense)
		{
			continue;
		}
		if (C->OpId == "rempart")
		{
			Reinforcements[Def] += 4;
		}
		if (ABrecheBot* B = Cast<ABrecheBot>(C))
		{
			B->Tasks.Reset();
			Defenders.Add(B);
		}
	}
	ReinforcementsAtStart = Reinforcements[Def];
	if (!Defenders.Num())
	{
		return;
	}
	// Until the port has rooms and bomb sites, the panels around the objective stand in for Godot's
	// reinforce_targets(): walls within 9 m on its floor, and the hatches above or below it.
	const FVector Obj = ObjectivePoint();
	TArray<ABrecheWall*> Targets;
	for (TActorIterator<ABrecheWall> It(GetWorld()); It; ++It)
	{
		ABrecheWall* W = *It;
		const bool bFloor = W->Kind == EBrecheWallKind::Floor;
		const FVector C = W->FromPanel(FVector(W->WidthM * 0.5f, W->HeightM * 0.5f, 0.f));
		if (W->CanReinforce() && FVector::Dist2D(C, Obj) < 900.f && FMath::Abs(C.Z - Obj.Z) < (bFloor ? 350.f : 200.f))
		{
			Targets.Add(W);
		}
	}
	for (int32 I = Targets.Num() - 1; I > 0; --I)
	{
		Targets.Swap(I, FMath::RandHelper(I + 1));
	}
	for (int32 K = 0; K < Targets.Num(); ++K)
	{
		ABrecheWall* W = Targets[K];
		FVector Stand;
		if (W->Kind == EBrecheWallKind::Floor)
		{
			// Godot's reinforce_stand_point(): on top of the hatch, 0.9 m to its side.
			Stand = W->FromPanel(FVector(W->WidthM * 0.5f, W->HeightM * 0.5f, -0.1f)) + FVector(0.f, 90.f, 10.f);
		}
		else
		{
			// On the objective's side of the wall, 0.75 m from it.
			const FVector C = W->FromPanel(FVector(W->WidthM * 0.5f, 0.f, 0.f));
			const float S = FVector::DotProduct(Obj - C, W->Front()) >= 0.f ? 1.f : -1.f;
			Stand = W->FromPanel(FVector(W->WidthM * 0.5f, 0.f, 0.75f * S));
		}
		Defenders[K % Defenders.Num()]->Tasks.Add({W, Stand});
	}
	UE_LOG(LogTemp, Display, TEXT("BRECHE reinforce targets %d around %s, %d defending bots, %d reinforcements"), Targets.Num(), *Obj.ToString(), Defenders.Num(), Reinforcements[Def]);
}

void ABrecheGameMode::CollectStats()
{
	if (bStatsCollected || Round == 0)
	{
		return;
	}
	bStatsCollected = true;
	for (ABrecheCombatant* C : Combatants)
	{
		if (!IsValid(C))
		{
			continue;
		}
		FBrecheStat& St = Stats.FindOrAdd(C->DisplayName);
		St.Team = C->Side == RoundSide ? 0 : 1;
		St.Op = BrecheCatalog::Operator(C->OpId).Name;
		St.Kills += C->Kills;
		St.Deaths += C->Deaths;
		St.Score += C->Score;
	}
}

void ABrecheGameMode::MenuStartMatch(EBrecheSide Side, int32 Skill)
{
	StartMatch(Side == EBrecheSide::Attack, Skill);
}

void ABrecheGameMode::EnterSelect()
{
	ClearRound();
	Phase = EBrechePhase::Select;
	UGameplayStatics::SetGlobalTimeDilation(this, 1.f);
	MenuCamera();
	if (Menus)
	{
		Menus->ShowSelect();
	}
}

void ABrecheGameMode::BeginRound()
{
	if (Phase == EBrechePhase::Select)
	{
		StartRound();
	}
}

void ABrecheGameMode::QuitToMenu()
{
	UGameplayStatics::SetGamePaused(this, false);
	UGameplayStatics::SetGlobalTimeDilation(this, 1.f);
	bStatsCollected = true;  // an abandoned round is not counted
	ClearRound();
	Phase = EBrechePhase::Select;
	Round = 0;
	MenuCamera();
	if (Menus)
	{
		Menus->ShowMain();
	}
}

void ABrecheGameMode::TogglePause()
{
	if (!Menus || !Player || Phase == EBrechePhase::Select || Phase == EBrechePhase::MatchEnd)
	{
		return;
	}
	if (UGameplayStatics::IsGamePaused(this))
	{
		Resume();
		return;
	}
	UGameplayStatics::SetGamePaused(this, true);
	Player->ClearHeldInput();
	Menus->ShowPause();
}

void ABrecheGameMode::Resume()
{
	UGameplayStatics::SetGamePaused(this, false);
	if (Menus)
	{
		Menus->Hide();
	}
}

void ABrecheGameMode::MenuCamera()
{
	UWorld* W = GetWorld();
	if (!MenuCam)
	{
		// The house: the middle of the walls.
		FBox Box(ForceInit);
		for (TActorIterator<ABrecheWall> It(W); It; ++It)
		{
			Box += It->GetActorLocation();
		}
		MenuCenter = Box.IsValid ? Box.GetCenter() : FVector::ZeroVector;
		MenuCenter.Z = 0.f;
		MenuAngle = -2.2f;
		MenuCam = W->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), FTransform(MenuCenter + FVector(0, 0, 900.f)));
	}
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(W, 0))
	{
		PC->SetViewTarget(MenuCam);
	}
}
