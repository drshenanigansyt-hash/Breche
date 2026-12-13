#include "Anim/BrecheArmsAnim.h"
#include "Anim/BrecheAnimPose.h"
#include "Actors/BrechePlayer.h"
#include "Animation/AnimSequenceBase.h"

void FBrecheArmsAnimProxy::PreUpdate(UAnimInstance* Instance, float Dt)
{
	FAnimInstanceProxy::PreUpdate(Instance, Dt);
	Clips = CastChecked<UBrecheArmsAnim>(Instance)->Clips;
	// The arms hang under the camera of the player's pawn.
	const ABrechePlayer* P = Cast<ABrechePlayer>(Instance->GetOwningActor());
	if (!P || !P->Weapons.IsValidIndex(P->Current))
	{
		return;
	}
	const FBrecheWeapon& W = P->Weapon();
	if (W.Id != Weapon)
	{
		Weapon = W.Id;
		OneShot = "Draw";
		OneShotTime = 0.f;
		LastShotIndex = W.ShotIndex;
	}
	// A shot: SinceShot went back to zero, or the burst count moved.
	if (W.SinceShot < LastSinceShot - 0.001f || W.ShotIndex != LastShotIndex)
	{
		if (W.SinceShot < 0.1f && OneShot != "Draw")
		{
			OneShot = "Fire";
			OneShotTime = 0.f;
		}
	}
	LastShotIndex = W.ShotIndex;
	LastSinceShot = W.SinceShot;
	Ads = P->Ads;
	bSprinting = P->IsSprinting();
	ReloadProgress = W.Reloading() && W.Data ? 1.f - W.ReloadLeft / FMath::Max(W.Data->Reload, 0.01f) : -1.f;
}

void FBrecheArmsAnimProxy::Update(float Dt)
{
	FAnimInstanceProxy::Update(Dt);
	Time += Dt;
	SprintBlend = FMath::FInterpTo(SprintBlend, bSprinting ? 1.f : 0.f, Dt, 8.f);
	if (!OneShot.IsNone())
	{
		OneShotTime += Dt;
		if (OneShotTime > BrechePose::Length(Clip(*OneShot.ToString())))
		{
			OneShot = NAME_None;
		}
	}
}

const UAnimSequenceBase* FBrecheArmsAnimProxy::Clip(const TCHAR* Suffix) const
{
	const TObjectPtr<UAnimSequenceBase>* C = Clips.Find(FName(*FString::Printf(TEXT("%s_%s"), *Weapon.ToString(), Suffix)));
	return C ? C->Get() : nullptr;
}

bool FBrecheArmsAnimProxy::Evaluate(FPoseContext& Output)
{
	if (!BrechePose::Sample(Clip(TEXT("Idle")), Time, true, Output))
	{
		Output.ResetToRefPose();
		return true;
	}
	if (Ads > 0.01f)
	{
		FPoseContext A(this);
		if (BrechePose::Sample(Clip(TEXT("Ads")), Time, true, A))
		{
			BrechePose::Blend(Output, A, Ads);
		}
	}
	if (SprintBlend > 0.01f)
	{
		FPoseContext S(this);
		if (BrechePose::Sample(Clip(TEXT("Sprint")), Time, true, S))
		{
			BrechePose::Blend(Output, S, SprintBlend);
		}
	}
	if (ReloadProgress >= 0.f)
	{
		FPoseContext R(this);
		const UAnimSequenceBase* Seq = Clip(TEXT("Reload"));
		if (BrechePose::Sample(Seq, ReloadProgress * BrechePose::Length(Seq), false, R))
		{
			BrechePose::Blend(Output, R, FMath::Clamp(FMath::Min(ReloadProgress, 1.f - ReloadProgress) * 12.f, 0.f, 1.f));
		}
	}
	else if (!OneShot.IsNone())
	{
		FPoseContext O(this);
		const UAnimSequenceBase* Seq = Clip(*OneShot.ToString());
		if (BrechePose::Sample(Seq, OneShotTime, false, O))
		{
			// The fire kick plays from the aimed or hip pose; the draw starts fully on its clip.
			const float Len = BrechePose::Length(Seq);
			const float W = OneShot == "Draw" ? FMath::Clamp((Len - OneShotTime) * 8.f, 0.f, 1.f) : FMath::Clamp((Len - OneShotTime) * 10.f, 0.f, 1.f);
			BrechePose::Blend(Output, O, W);
		}
	}
	return true;
}
