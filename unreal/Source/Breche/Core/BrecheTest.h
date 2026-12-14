#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "BrecheTest.generated.h"

class ABrecheGameMode;
class ABrecheDoor;
class ACameraActor;

/**
 * Automated checks of a running match (the Godot tests/runner.gd for Unreal), active only with
 * -BrecheTest on the command line:
 *
 *	UnrealEditor-Cmd.exe Breche.uproject /Game/Breche/Maps/Pavillon -game -nullrhi -nosound -BrecheTest
 *		[-BrecheShots=<folder>] (with -RenderOffscreen instead of -nullrhi) [-BrecheSeconds=<real limit>]
 *
 * Prints one line per check, "BRECHE_TEST <name> OK|FAIL <detail>", then quits: the player spawns, bots
 * move, see and shoot, the dead go limp (ragdoll), rounds follow each other, a door opens on F and in
 * front of bots, a bullet goes through a door,
 * a bullet goes through a wall and cracks it, a breach lets people and paths through. With -BrecheShots it saves views as PNG on the way.
 *
 * With -BrecheShowcase instead, it hides the combatants and the HUD and saves the views of the Godot
 * `map` test (tests/runner.gd MAP_SHOTS, same positions and field of view) as ue_<name>.png, for the
 * side-by-side comparison.
 */
UCLASS()
class BRECHE_API UBrecheTest : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UBrecheTest, STATGROUP_Tickables); }
	virtual bool IsTickable() const override { return bActive; }
	virtual bool IsTickableWhenPaused() const override { return bMenuTest; }

private:
	void Report(const FString& Name, bool bOk, const FString& Detail);
	void Shot(const FString& Name, bool bUI = false);
	void ViewFrom(const FVector& Eye, const FVector& Target);
	void ViewPlayer();
	ABrecheDoor* NearestDoor(const FVector& P, bool bClosed, ABrecheDoor* Except = nullptr) const;
	void Finish();
	void TickShowcase(float Real);
	void TickMenus();
	bool bMenuTest = false;

	bool bActive = false;
	bool bShowcase = false;
	int32 ShowcaseShot = -1;
	bool bShowcaseTaken = false;
	double ShowcaseAt = 0.0;
	FString ShotDir;
	double Started = 0.0;
	float Limit = 300.f;
	float GameTime = 0.f;
	int32 Step = 0;
	float StepAt = 0.f;
	TMap<FString, bool> Results;
	TMap<TWeakObjectPtr<AActor>, FVector> StartPos;
	TSet<TWeakObjectPtr<AActor>> RagdollChecked;
	TSet<TWeakObjectPtr<AActor>> Movers;
	int32 BotCount = 0;
	int32 AttackBots = 0;
	int32 AttackMovers = 0;
	TMap<TWeakObjectPtr<ABrecheDoor>, bool> DoorWasOpen;
	int32 BotDoorOpens = 0;
	bool DoorAimed = false;
	bool bSawEnemy = false;
	int32 Ragdolls = 0;
	int32 DeadChecked = 0;
	int32 FirstRound = 0;
	TWeakObjectPtr<ABrecheDoor> TestDoor;
	TWeakObjectPtr<class ABrecheCombatant> RagdollBody;
	float RagdollShotAt = 0.f;
	TWeakObjectPtr<ACameraActor> Camera;
	TWeakObjectPtr<class ABrecheWall> TestWall;
	FVector NavA = FVector::ZeroVector;
	FVector NavB = FVector::ZeroVector;
	float PathBefore = -1.f;
	int32 Removed = 0;
};
