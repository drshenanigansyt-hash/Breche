#include "Anim/BrecheAnimPose.h"
#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AnimInstanceProxy.h"

float BrechePose::Length(const UAnimSequenceBase* Seq)
{
	return Seq ? FMath::Max(Seq->GetPlayLength(), 0.001f) : 1.f;
}

bool BrechePose::Sample(const UAnimSequenceBase* Seq, float Time, bool bLoop, FPoseContext& Out)
{
	if (!Seq)
	{
		return false;
	}
	const float Len = Length(Seq);
	const float T = bLoop ? FMath::Fmod(FMath::Fmod(Time, Len) + Len, Len) : FMath::Clamp(Time, 0.f, Len);
	FAnimationPoseData Data(Out);
	Seq->GetAnimationPose(Data, FAnimExtractContext(double(T), false));
	return true;
}

void BrechePose::Blend(FPoseContext& Out, const FPoseContext& Other, float Alpha, const TBitArray<>* Mask)
{
	if (Alpha <= 0.f)
	{
		return;
	}
	Alpha = FMath::Min(Alpha, 1.f);
	for (FCompactPoseBoneIndex I : Out.Pose.ForEachBoneIndex())
	{
		if (Mask && !(*Mask)[I.GetInt()])
		{
			continue;
		}
		FTransform& A = Out.Pose[I];
		A.BlendWith(Other.Pose[I], Alpha);
		A.NormalizeRotation();
	}
}

TBitArray<> BrechePose::BranchMask(const FPoseContext& Ctx, FName Root)
{
	const FBoneContainer& Bones = Ctx.Pose.GetBoneContainer();
	const FReferenceSkeleton& Ref = Bones.GetReferenceSkeleton();
	const int32 RootIndex = Ref.FindBoneIndex(Root);
	TBitArray<> Mask(false, Ctx.Pose.GetNumBones());
	if (RootIndex == INDEX_NONE)
	{
		return Mask;
	}
	for (FCompactPoseBoneIndex I : Ctx.Pose.ForEachBoneIndex())
	{
		int32 B = Bones.MakeMeshPoseIndex(I).GetInt();
		while (B != INDEX_NONE)
		{
			if (B == RootIndex)
			{
				Mask[I.GetInt()] = true;
				break;
			}
			B = Ref.GetParentIndex(B);
		}
	}
	return Mask;
}

void BrechePose::DirectionWeights(const FVector2D& LocalDir, float Out[4])
{
	Out[0] = Out[1] = Out[2] = Out[3] = 0.f;
	if (LocalDir.IsNearlyZero())
	{
		Out[0] = 1.f;
		return;
	}
	const FVector2D D = LocalDir.GetSafeNormal();
	// Between the two nearest of the four directions, by angle.
	const float A = FMath::Atan2(D.Y, D.X);  // 0 forward, +pi/2 right
	const float Q = A / HALF_PI;  // -2..2
	const int32 Order[5] = {1, 2, 0, 3, 1};  // B, L, F, R, B around the circle from -pi
	const float P = Q + 2.f;  // 0..4
	const int32 K = FMath::Clamp(FMath::FloorToInt(P), 0, 3);
	const float F = P - K;
	Out[Order[K]] += 1.f - F;
	Out[Order[K + 1]] += F;
}
