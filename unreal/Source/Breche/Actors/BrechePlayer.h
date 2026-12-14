#pragma once

#include "CoreMinimal.h"
#include "Actors/BrecheCombatant.h"
#include "InputActionValue.h"
#include "BrechePlayer.generated.h"

class UCameraComponent;
class USkeletalMeshComponent;
class UInputAction;
class UInputMappingContext;

/**
 * The player's operator (scripts/actors/player.gd): first-person view with fp_arms on the camera,
 * weight in the movement, lean, sprint, crouch toggle, aim, recoil pattern with recovery and pull-down,
 * head bob, suppression tremble, interaction with doors. Inputs are built in code (no input assets).
 */
UCLASS()
class BRECHE_API ABrechePlayer : public ABrecheCombatant
{
	GENERATED_BODY()

public:
	ABrechePlayer();

	static constexpr float InteractRange = 170.f;

	/** 0..1 aim-down-sights blend. */
	float Ads = 0.f;
	float Pitch = 0.f;  // degrees, + up
	FString InteractHint;
	float InteractProgress = 0.f;  // 0..1 while a held interaction runs
	FString Message;
	float MessageUntil = 0.f;
	float DamageFlash = 0.f;
	FVector DamageDir = FVector::ZeroVector;

	virtual FVector AimDirection() const override;
	virtual void Setup(ABrecheGameMode* InGame, EBrecheSide InSide, FName InOp, FName Primary, const FString& InName) override;
	/** The door or other usable thing in front of the player (tests). */
	AActor* InteractTargetActor() const { return InteractTarget.Get(); }
	void Say(const FString& Text, float Seconds = 2.5f);
	virtual void Die(ABrecheCombatant* Killer, bool bHeadshot) override;
	/** Living teammate currently on camera; never returns an opponent. */
	const ABrecheCombatant* GetSpectateTarget() const;
	bool IsSprinting() const { return bSprinting; }

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
	virtual void PawnClientRestart() override;
	virtual void OnSuppressed(float Amount, const FVector& At) override;
	virtual void OnDamaged(float Amount, ABrecheCombatant* Attacker) override;
	virtual void OnLanded(float SpeedMs) override;
	virtual void OnWeaponChanged() override;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Arms;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> ArmsGun;

private:
	void BuildInput();
	void Move(const FInputActionValue& V);
	void Look(const FInputActionValue& V);
	void TryFire();
	void Reload();
	void ToggleCrouch();
	void Interact();
	void UpdateInteraction(float Dt);
public:
	/** Held keys whose release the menu swallowed would stay down after it (idea from Codex's pause patch). */
	void ClearHeldInput();
private:
	friend class UBrecheTest;
	void UpdateView(float Dt);
	void UpdateCameraFov();
	void CycleSpectateTarget(int32 Direction);
	void UpdateSpectatorView();
	TWeakObjectPtr<ABrecheCombatant> SpectateTarget;
	FTransform EliminatedView;
	float SpectateYaw = 0.f;
	float CloseToWall() const;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> Context;

	UPROPERTY(Transient)
	TMap<FName, TObjectPtr<UInputAction>> Actions;

	FVector2D MoveInput = FVector2D::ZeroVector;
	bool bFireHeld = false;
	bool bAimHeld = false;
	bool bSprintHeld = false;
	bool bLeanLeft = false;
	bool bLeanRight = false;
	bool bSprinting = false;
	float RecoilDebt = 0.f;  // degrees climbed by recoil and not yet pulled down
	float Bob = 0.f;
	float LandDip = 0.f;
	FVector2D Shake = FVector2D::ZeroVector;
	float WhizAt = -10.f;
	float WeaponClearance = 0.f;
	TWeakObjectPtr<AActor> InteractTarget;
	TWeakObjectPtr<class ABrecheWall> ReinforceTarget;
	bool bInteractHeld = false;
	float InteractTime = 0.f;
};
