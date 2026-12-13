#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimNodeBase.h"

class UAnimSequenceBase;

/**
 * Pose helpers for the native anim instances (UBrecheOperatorAnim, UBrecheArmsAnim): they evaluate their
 * clips in code, like the Godot AnimationTrees, so the Animation Blueprints need no graph.
 */
namespace BrechePose
{
	/** `Seq` at `Time` seconds (wrapped when bLoop) into `Out`; false (pose untouched) without a clip. */
	bool Sample(const UAnimSequenceBase* Seq, float Time, bool bLoop, FPoseContext& Out);

	/** Out = lerp(Out, Other, Alpha) on every bone, or only on `Mask` bones when given. */
	void Blend(FPoseContext& Out, const FPoseContext& Other, float Alpha, const TBitArray<>* Mask = nullptr);

	/** Compact pose bones that are `Root` or below it (by name in the reference skeleton). */
	TBitArray<> BranchMask(const FPoseContext& Ctx, FName Root);

	/** Weights for a 4-way directional blend (F, B, L, R) from a local move direction (X forward, Y right). */
	void DirectionWeights(const FVector2D& LocalDir, float Out[4]);

	float Length(const UAnimSequenceBase* Seq);
}
