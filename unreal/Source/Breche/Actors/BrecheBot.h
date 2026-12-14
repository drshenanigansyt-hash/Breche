#pragma once

#include "CoreMinimal.h"
#include "Actors/BrecheCombatant.h"
#include "BrecheBot.generated.h"

class AAIController;

/**
 * A bot (scripts/actors/bot.gd), first part: sight with reaction time by skill, turn rate and aim error,
 * bursts, reloads and weapon swap, hearing (investigates noises), suppression (slower reaction, crouch
 * peeks), attackers push to the objective, defenders hold around it. Moves on the navmesh.
 * Breaching, gadgets, reinforcement and drones come in the next part.
 */
UCLASS()
class BRECHE_API ABrecheBot : public ABrecheCombatant
{
	GENERATED_BODY()

public:
	ABrecheBot();

	int32 Skill = 1;

	void Hear(const FVector& Pos);

	/** Preparation work handed out by the game mode: a panel to reinforce and where to stand. */
	struct FReinforceTask
	{
		TWeakObjectPtr<class ABrecheWall> Wall;
		FVector Stand;
	};
	TArray<FReinforceTask> Tasks;
	bool CanSee(const ABrecheCombatant* C) const;
	virtual FVector AimDirection() const override { return Look; }

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual void OnSuppressed(float Amount, const FVector& At) override;
	virtual void OnDamaged(float Amount, ABrecheCombatant* Attacker) override;

private:
	struct FSkill
	{
		float Reaction;
		float Turn;  // degrees per second
		float Error;  // degrees of spread added
		float Head;  // chance to aim at the head
	};
	static const FSkill& SkillData(int32 Level);

	void Decide();
	bool DoPrepTasks();
	void FinishBusy();
	void ScanEnemies();
	bool Combat(float Dt);
	void IdleScan(float Dt);
	void Go(const FVector& P);
	/** Has a goal it is far from, but is not walking to it any more. */
	bool IsStalled() const;
	void FaceLook();
	AAIController* AI() const;

	TWeakObjectPtr<ABrecheCombatant> Target;
	float TargetSince = 0.f;
	float Reaction = 0.4f;
	FVector Look = FVector::ForwardVector;
	int32 Burst = 0;
	float BurstPause = 0.f;
	FVector Heard = FVector::ZeroVector;
	float HeardAt = -100.f;
	float Think = 0.f;
	FVector Goal = FVector::ZeroVector;
	bool bHasGoal = false;
	float BusyLeft = 0.f;
	int32 TaskTries = 0;
	FVector HoldPoint = FVector::ZeroVector;
	float IdleLook = 0.f;
	bool bCrouchPeek = false;
};
