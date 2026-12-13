#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "BrecheArmsAnim.generated.h"

class UAnimSequenceBase;

struct FBrecheArmsAnimProxy : public FAnimInstanceProxy
{
	FBrecheArmsAnimProxy() = default;
	explicit FBrecheArmsAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* Instance, float Dt) override;
	virtual void Update(float Dt) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	TMap<FName, TObjectPtr<UAnimSequenceBase>> Clips;
	FName Weapon;
	float Ads = 0.f;
	bool bSprinting = false;
	float ReloadProgress = -1.f;
	float Time = 0.f;
	float SprintBlend = 0.f;
	/** One-shot clips: Draw after a weapon change, Fire after a shot. */
	FName OneShot;
	float OneShotTime = 0.f;
	int32 LastShotIndex = 0;
	float LastSinceShot = 10.f;

private:
	const UAnimSequenceBase* Clip(const TCHAR* Suffix) const;
};

/**
 * The first-person arms (scripts/actors/player.gd, fp_arms.glb): per weapon, <id>_Idle blended to _Ads by
 * the aim, _Sprint while sprinting, _Draw when the weapon comes out, _Fire after a shot, _Reload over the
 * reload time. Evaluated in code; ABP_Arms only names the clips (Clips, by Godot clip name).
 */
UCLASS(Blueprintable)
class BRECHE_API UBrecheArmsAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** fp_arms.glb's clips by name: fa9_Idle, fa9_Ads, p9_Reload... */
	UPROPERTY(EditDefaultsOnly, Category = "Brèche")
	TMap<FName, TObjectPtr<UAnimSequenceBase>> Clips;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FBrecheArmsAnimProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override { delete Proxy; }
};
