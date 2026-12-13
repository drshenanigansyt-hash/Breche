#include "Anim/BrecheOperatorAnim.h"
#include "Anim/BrecheAnimPose.h"
#include "Actors/BrecheCombatant.h"
#include "Actors/BrechePlayer.h"
#include "Animation/AnimSequenceBase.h"

namespace
{
	constexpr float WalkSpeed = 150.f;  // cm/s: below, walk cycle; above, jog
	constexpr float JogSpeed = 330.f;
	constexpr float SprintSpeed = 480.f;
}

void FBrecheOperatorAnimProxy::PreUpdate(UAnimInstance* Instance, float Dt)
{
	FAnimInstanceProxy::PreUpdate(Instance, Dt);
	const UBrecheOperatorAnim* Anim = CastChecked<UBrecheOperatorAnim>(Instance);
	Clips = Anim->Clips;
	In = FBrecheOperatorPoseInput();
	const ABrecheCombatant* C = Cast<ABrecheCombatant>(Instance->TryGetPawnOwner());
	if (!C)
	{
		return;
	}
	const FVector V = C->GetVelocity();
	const FRotator Yaw(0.f, C->GetActorRotation().Yaw, 0.f);
	const FVector L = Yaw.UnrotateVector(V);
	In.LocalVelocity = FVector2D(L.X, L.Y);
	In.bCrouching = C->bCrouching;
	const ABrechePlayer* P = Cast<ABrechePlayer>(C);
	In.bSprinting = P ? P->IsSprinting() : (!C->bCrouching && L.X > SprintSpeed * 0.92f);
	In.bAlive = C->bAlive;
	In.AimPitch = C->AimPitch;
	In.Lean = C->Lean;
	if (C->Weapons.IsValidIndex(C->Current))
	{
		const FBrecheWeapon& W = C->Weapon();
		In.bPistol = W.Id == "p9" || W.Id == "m44";
		if (W.Reloading() && W.Data)
		{
			In.ReloadProgress = 1.f - W.ReloadLeft / FMath::Max(W.Data->Reload, 0.01f);
		}
	}
}

void FBrecheOperatorAnimProxy::Update(float Dt)
{
	FAnimInstanceProxy::Update(Dt);
	const float Speed = In.LocalVelocity.Size();
	Moving = FMath::FInterpTo(Moving, Speed > 20.f ? 1.f : 0.f, Dt, 8.f);
	IdleTime += Dt;
	// One cycle per stride: the cycle rate follows the speed against the clip's own pace.
	const TCHAR* Cycle = In.bSprinting ? TEXT("Sprint") : In.bCrouching ? TEXT("Crouch_F") : Speed < WalkSpeed ? TEXT("Walk_F") : TEXT("Jog_F");
	const float Ref = In.bSprinting ? SprintSpeed : In.bCrouching ? 120.f : Speed < WalkSpeed ? WalkSpeed : JogSpeed;
	const float Len = BrechePose::Length(Clip(Cycle));
	Phase = FMath::Fmod(Phase + Dt / Len * FMath::Clamp(Speed / Ref, 0.5f, 1.6f), 1.f);
}

const UAnimSequenceBase* FBrecheOperatorAnimProxy::Clip(const TCHAR* Name) const
{
	const TObjectPtr<UAnimSequenceBase>* C = Clips.Find(FName(Name));
	return C ? C->Get() : nullptr;
}

void FBrecheOperatorAnimProxy::Locomotion(FPoseContext& Out)
{
	const TCHAR* IdleName = In.bCrouching ? TEXT("Crouch_Idle") : TEXT("Idle");
	if (!BrechePose::Sample(Clip(IdleName), IdleTime, true, Out))
	{
		Out.ResetToRefPose();
	}
	if (Moving < 0.01f)
	{
		return;
	}
	FPoseContext Move(this);
	if (In.bSprinting && Clip(TEXT("Sprint")))
	{
		BrechePose::Sample(Clip(TEXT("Sprint")), Phase * BrechePose::Length(Clip(TEXT("Sprint"))), true, Move);
	}
	else
	{
		const float Speed = In.LocalVelocity.Size();
		const TCHAR* Set = In.bCrouching ? TEXT("Crouch") : Speed < WalkSpeed ? TEXT("Walk") : TEXT("Jog");
		const TCHAR* Dirs[4] = {TEXT("F"), TEXT("B"), TEXT("L"), TEXT("R")};
		float W[4];
		BrechePose::DirectionWeights(In.LocalVelocity, W);
		bool bFirst = true;
		float Sum = 0.f;
		for (int32 K = 0; K < 4; ++K)
		{
			if (W[K] < 0.01f)
			{
				continue;
			}
			const UAnimSequenceBase* S = Clip(*FString::Printf(TEXT("%s_%s"), Set, Dirs[K]));
			if (!S)
			{
				continue;
			}
			if (bFirst)
			{
				BrechePose::Sample(S, Phase * BrechePose::Length(S), true, Move);
				bFirst = false;
				Sum = W[K];
			}
			else
			{
				FPoseContext Other(this);
				BrechePose::Sample(S, Phase * BrechePose::Length(S), true, Other);
				Sum += W[K];
				BrechePose::Blend(Move, Other, W[K] / Sum);
			}
		}
		if (bFirst)
		{
			return;
		}
	}
	BrechePose::Blend(Out, Move, Moving);
}

void FBrecheOperatorAnimProxy::Aim(FPoseContext& Out)
{
	// Upper body: the aim pose for the pitch (U at +60, M at 0, D at -60) and the lean (L, C, R).
	const TCHAR* Prefix = In.bPistol ? TEXT("PAim") : TEXT("Aim");
	const float P = FMath::Clamp(In.AimPitch / 60.f, -1.f, 1.f);
	const TCHAR* Col = In.Lean < -0.3f ? TEXT("L") : In.Lean > 0.3f ? TEXT("R") : TEXT("C");
	const UAnimSequenceBase* Mid = Clip(*FString::Printf(TEXT("%s_%s_M"), Prefix, Col));
	const UAnimSequenceBase* Ext = Clip(*FString::Printf(TEXT("%s_%s_%s"), Prefix, Col, P >= 0.f ? TEXT("U") : TEXT("D")));
	if (!Mid)
	{
		return;
	}
	FPoseContext AimPose(this);
	BrechePose::Sample(Mid, 0.f, false, AimPose);
	if (Ext && FMath::Abs(P) > 0.01f)
	{
		FPoseContext Far(this);
		BrechePose::Sample(Ext, 0.f, false, Far);
		BrechePose::Blend(AimPose, Far, FMath::Abs(P));
	}
	const TBitArray<> Upper = BrechePose::BranchMask(Out, "spine");
	BrechePose::Blend(Out, AimPose, 1.f, &Upper);
	if (In.ReloadProgress >= 0.f)
	{
		const UAnimSequenceBase* R = Clip(In.bPistol ? TEXT("Reload_Pistol") : TEXT("Reload"));
		if (R)
		{
			FPoseContext Reload(this);
			BrechePose::Sample(R, In.ReloadProgress * BrechePose::Length(R), false, Reload);
			// Fades in and out over the first and last tenth so the hands do not snap.
			const float W = FMath::Clamp(FMath::Min(In.ReloadProgress, 1.f - In.ReloadProgress) * 10.f, 0.f, 1.f);
			BrechePose::Blend(Out, Reload, W, &Upper);
		}
	}
}

bool FBrecheOperatorAnimProxy::Evaluate(FPoseContext& Output)
{
	Locomotion(Output);
	if (!In.bSprinting)
	{
		Aim(Output);
	}
	return true;
}
