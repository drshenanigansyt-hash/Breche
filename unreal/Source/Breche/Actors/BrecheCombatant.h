#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Core/BrecheTypes.h"
#include "Data/BrecheWeapon.h"
#include "BrecheCombatant.generated.h"

class ABrecheGameMode;
class UCapsuleComponent;
class USphereComponent;
class UStaticMeshComponent;

DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnCombatantDied, ABrecheCombatant* /*Victim*/, ABrecheCombatant* /*Killer*/, bool /*bHeadshot*/);

/**
 * Shared by the player and the bots (scripts/actors/combatant.gd): health, weapons, gadgets, hitboxes
 * with leg / arm / torso zones and wounds, suppression by close bullets, shots through doors and soft
 * walls, death with a ragdoll.
 */
UCLASS(Abstract)
class BRECHE_API ABrecheCombatant : public ACharacter
{
	GENERATED_BODY()

public:
	ABrecheCombatant();

	static constexpr float StandEye = 162.f;
	static constexpr float CrouchEye = 105.f;
	static constexpr float BaseSpeed = 3.5f;  // m/s

	FOnCombatantDied OnDied;

	UPROPERTY(Transient)
	TObjectPtr<ABrecheGameMode> Game;

	EBrecheSide Side = EBrecheSide::Attack;
	FName OpId = "recrue_atk";
	const struct FOperatorData* Op = nullptr;
	FString DisplayName = TEXT("?");
	bool bIsPlayer = false;
	float Health = 100.f;
	float MaxHealth = 100.f;
	bool bAlive = true;
	TArray<FBrecheWeapon> Weapons;
	int32 Current = 0;
	TMap<FName, int32> Gadgets;
	bool bCrouching = false;
	float Lean = 0.f;  // -1 left .. 1 right
	bool bAiming = false;
	float SlowedUntil = 0.f;
	float RevealedUntil = 0.f;
	int32 Kills = 0;
	int32 Deaths = 0;
	int32 Score = 0;
	bool bCarriesDefuser = false;
	FName BusyAction;  // "plant", "disable", "reinforce", "barricade": blocks shooting
	/** Bullets passing close: 0..1, fades. Shakes the aim and widens the spread. */
	float Suppression = 0.f;
	/** Wounds until the end of the round: a leg limps (slower, no sprint), an arm shakes the aim. */
	bool bLegWound = false;
	bool bArmWound = false;
	/** Pitch of the aim in degrees (bots, third-person aim offset). */
	float AimPitch = 0.f;
	/** Bullets fired since spawning (tests and stats). */
	int32 ShotsFired = 0;

	/** Suit colour of a side (Match.ATTACK_SUIT / DEFENSE_SUIT in Godot), linear. */
	static FLinearColor SuitColor(EBrecheSide InSide);
	/** Team colours on the Tint_Main / Tint_Accent / Tint_Suit slots of `Target` (Assets.tint in Godot). */
	void ApplyTint(class UMeshComponent* Target) const;

	/** Called by the match right after spawning. */
	virtual void Setup(ABrecheGameMode* InGame, EBrecheSide InSide, FName InOp, FName Primary, const FString& InName);

	FBrecheWeapon& Weapon() { return Weapons[Current]; }
	const FBrecheWeapon& Weapon() const { return Weapons[Current]; }
	float EyeHeight() const { return bCrouching ? CrouchEye : StandEye; }
	FVector EyePosition() const;
	FVector ChestPosition() const;
	FVector Forward() const { return GetActorForwardVector(); }
	/** Where the operator is looking (overridden). */
	virtual FVector AimDirection() const { return Forward(); }
	float MoveSpeed() const;  // cm/s
	float Clock() const;

	/** Shoots the current weapon from `Origin` along `Dir`, `Spread` in degrees. Returns the end of each pellet. */
	TArray<FVector> Fire(const FVector& Origin, const FVector& Dir, float Spread);
	static FVector SpreadDir(const FVector& Dir, float Degrees);
	/** One bullet: through soft walls, doors and barricades (weaker), stops on people and solid things. */
	FVector ShootRay(const FVector& Origin, const FVector& Dir, float Damage, float WallDamage, float FalloffM);
	void Melee();

	EHitZone HitZone(const FVector& P, bool bHead) const;
	virtual void TakeHit(float Amount, ABrecheCombatant* Attacker, bool bHeadshot, const FVector& Dir, const FVector& At);
	void HealFull() { Health = MaxHealth; }
	virtual void Die(ABrecheCombatant* Killer, bool bHeadshot);

	void Suppress(float Amount, const FVector& At);
	void SwitchWeapon(int32 I);
	int32 GadgetCount(FName Id) const { const int32* N = Gadgets.Find(Id); return N ? *N : 0; }
	bool UseGadgetCharge(FName Id);
	bool IsRevealed() const { return Clock() < RevealedUntil; }
	void Reveal(float Seconds) { RevealedUntil = FMath::Max(RevealedUntil, Clock() + Seconds); }

	/** Actors a bullet from this operator ignores (itself). */
	void AddIgnores(struct FCollisionQueryParams& Params) const;

protected:
	virtual void Tick(float Dt) override;
	virtual void Landed(const FHitResult& Hit) override;

	virtual void OnSuppressed(float Amount, const FVector& At) {}
	virtual void OnDamaged(float Amount, ABrecheCombatant* Attacker) {}
	virtual void OnLanded(float SpeedMs) {}
	/** The weapon in hand changed (the player rebuilds its arms). */
	virtual void OnWeaponChanged();

	void UpdateBody(float Dt);
	void Footsteps(float Dt);
	void PushProps();
	void SuppressNear(const FVector& Origin, const TArray<FVector>& Ends);

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UCapsuleComponent> BodyHitbox;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USphereComponent> HeadHitbox;

	/** The gun in the third-person hand (socket "weapon" of operator.glb's skeleton). */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> GunMesh;

	float StepTimer = 0.f;
	FVector LastHitDir = FVector::ZeroVector;  // longer than 1 for blasts
	FVector LastHitPos = FVector::ZeroVector;
	bool bHasLastHitPos = false;
	float FallSpeed = 0.f;
};
