#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "BrecheOperatorAnim.generated.h"

class UAnimSequenceBase;

/** What the operator's pose needs, copied from the pawn on the game thread. */
struct FBrecheOperatorPoseInput
{
	FVector2D LocalVelocity = FVector2D::ZeroVector;  // cm/s, X forward, Y right
	bool bCrouching = false;
	bool bSprinting = false;
	bool bPistol = false;
	bool bAlive = true;
	float AimPitch = 0.f;  // degrees, + up
	float Lean = 0.f;  // -1..1
	float ReloadProgress = -1.f;  // 0..1 while reloading
};

struct FBrecheOperatorAnimProxy : public FAnimInstanceProxy
{
	FBrecheOperatorAnimProxy() = default;
	explicit FBrecheOperatorAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* Instance, float Dt) override;
	virtual void Update(float Dt) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	TMap<FName, TObjectPtr<UAnimSequenceBase>> Clips;
	FBrecheOperatorPoseInput In;
	float Phase = 0.f;  // locomotion cycle 0..1, shared by every direction
	float IdleTime = 0.f;
	float Moving = 0.f;  // 0 idle .. 1 moving, smoothed

private:
	const UAnimSequenceBase* Clip(const TCHAR* Name) const;
	void Locomotion(FPoseContext& Out);
	void Aim(FPoseContext& Out);
};

/**
 * The third-person operator's animation (scripts/actors/character_visual.gd): directional walk, jog and
 * crouch cycles by speed, sprint, upper body aimed from the Aim_* / PAim_* poses by pitch and lean, reload
 * on the upper body. Evaluated in code; ABP_Operator only names the clips (Clips, by Godot clip name).
 * Death is the ragdoll (ABrecheCombatant::Die).
 */
UCLASS(Blueprintable)
class BRECHE_API UBrecheOperatorAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** operator.glb's clips by name: Idle, Walk_F, Jog_L, Crouch_Idle, Aim_C_M, PAim_R_U, Reload... */
	UPROPERTY(EditDefaultsOnly, Category = "Brèche")
	TMap<FName, TObjectPtr<UAnimSequenceBase>> Clips;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FBrecheOperatorAnimProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override { delete Proxy; }
};
