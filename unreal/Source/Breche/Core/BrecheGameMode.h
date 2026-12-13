#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Core/BrecheTypes.h"
#include "BrecheGameMode.generated.h"

class ABrecheCombatant;
class ABrechePlayer;
class ABrecheBot;

/**
 * The match (scripts/match.gd), first part: rounds of preparation then action, elimination or time out,
 * sides swap after the third round, first to 4. Defuser, reinforcements and cameras come with the map.
 * Spawns: PlayerStarts tagged "Attack" and "Defense". Objective: actors tagged "Objective" (bomb sites).
 */
UCLASS()
class BRECHE_API ABrecheGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ABrecheGameMode();

	static constexpr float PrepTime = 45.f;
	static constexpr float ActionTime = 180.f;
	static constexpr float EndTime = 6.f;
	static constexpr int32 RoundsToWin = 4;
	static constexpr int32 TeamSize = 5;

	/** Seconds since the match began (timers of wounds, reveals, slows). */
	float Clock = 0.f;
	EBrechePhase Phase = EBrechePhase::Select;
	float PhaseLeft = 0.f;
	int32 Round = 0;
	int32 ScoreAttack = 0;
	int32 ScoreDefense = 0;
	EBrecheSide PlayerSide = EBrecheSide::Attack;
	FName PlayerOp = "recrue_atk";
	FName PlayerPrimary = "fa9";
	/** 0 easy, 1 normal, 2 hard. */
	int32 BotSkill = 1;
	FString LastRoundText;

	UPROPERTY(Transient)
	TArray<TObjectPtr<ABrecheCombatant>> Combatants;

	UPROPERTY(Transient)
	TObjectPtr<ABrechePlayer> Player;

	/** The menu's choice; starts the next round with it (UMG operator screen calls this). */
	UFUNCTION(BlueprintCallable, Category = "Brèche")
	void ChooseOperator(FName Op, FName Primary);

	UFUNCTION(BlueprintCallable, Category = "Brèche")
	void StartMatch(bool bPlayerAttacks, int32 Skill);

	TArray<ABrecheCombatant*> AliveOf(EBrecheSide Side) const;
	/** Bots of the other side within `RadiusM` hear it. */
	void MakeNoise(const FVector& Pos, float RadiusM, ABrecheCombatant* Source);

	/** Reinforcements left per side (index EBrecheSide): 10 for the defenders, +4 with Rempart, as in Godot. */
	int32 Reinforcements[2] = {0, 0};
	int32 ReinforcementsAtStart = 0;
	void Spot(ABrecheCombatant* C, float Seconds);
	void PlayerHitMarker(bool bHead);
	float HitMarkerUntil = 0.f;
	bool bHitMarkerHead = false;

	/** "wood", "tile", "concrete", "grass": the physical material under `P` (PM_Wood -> "wood"). */
	FName SurfaceAt(const FVector& P) const;
	/** Under a roof. */
	bool IsInside(const FVector& P) const;
	/** A point bots of `Side` head for: objectives for both sides, else the defense spawns. */
	FVector ObjectivePoint() const;
	FVector RandomSpawnPoint(EBrecheSide Side) const;

	bool Running() const { return Phase == EBrechePhase::Prep || Phase == EBrechePhase::Action || Phase == EBrechePhase::Planted; }

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual APawn* SpawnDefaultPawnFor_Implementation(AController* NewPlayer, AActor* StartSpot) override;
	virtual bool PlayerCanRestart_Implementation(APlayerController* PC) override { return false; }

private:
	void StartRound();
	void EndRound(EBrecheSide Winner, const FString& Why);
	void ClearRound();
	void AssignReinforcements();
	ABrecheCombatant* SpawnCombatant(TSubclassOf<ABrecheCombatant> Class, EBrecheSide Side, int32 Index);
	void OnCombatantDied(ABrecheCombatant* Victim, ABrecheCombatant* Killer, bool bHeadshot);
	TArray<AActor*> StartsOf(EBrecheSide Side) const;
	int32 NameCursor = 0;
};
