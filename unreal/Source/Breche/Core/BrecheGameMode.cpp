#include "Core/BrecheGameMode.h"
#include "Core/BrecheAssets.h"
#include "Data/BrecheCatalog.h"
#include "Actors/BrechePlayer.h"
#include "Actors/BrecheBot.h"
#include "UI/BrecheHUD.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/PlayerController.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Kismet/GameplayStatics.h"
#include "EngineUtils.h"
#include "Map/BrecheWall.h"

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
	// Until the menus exist (Codex, UMG): straight into a match as the attacking recruit.
	StartMatch(true, 1);
}

void ABrecheGameMode::StartMatch(bool bPlayerAttacks, int32 Skill)
{
	PlayerSide = bPlayerAttacks ? EBrecheSide::Attack : EBrecheSide::Defense;
	BotSkill = Skill;
	ScoreAttack = ScoreDefense = 0;
	Round = 0;
	const FOperatorData& Op = BrecheCatalog::Operator(BrecheCatalog::Roster(PlayerSide).Last());
	PlayerOp = Op.Id;
	PlayerPrimary = Op.Primaries[0];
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
	if (Round == 4)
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
			const TArray<FString>& Names = BrecheCatalog::BotNames();
			Bot->Skill = BotSkill;
			Bot->Setup(this, S, Op.Id, Primary, Names[NameCursor++ % Names.Num()]);
			Bot->SpawnDefaultController();
			Combatants.Add(Bot);
		}
	}
	for (ABrecheCombatant* C : Combatants)
	{
		C->OnDied.AddUObject(this, &ABrecheGameMode::OnCombatantDied);
	}
	Phase = EBrechePhase::Prep;
	PhaseLeft = PrepTime;
	BrecheAssets::Play2D(this, "round_start", -4.f);
}

void ABrecheGameMode::ClearRound()
{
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
}

void ABrecheGameMode::Tick(float Dt)
{
	Super::Tick(Dt);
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
			if (ScoreAttack >= RoundsToWin || ScoreDefense >= RoundsToWin)
			{
				Phase = EBrechePhase::MatchEnd;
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
