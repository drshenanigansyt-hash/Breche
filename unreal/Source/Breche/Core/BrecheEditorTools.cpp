#include "Core/BrecheEditorTools.h"
#include "Core/BrecheTypes.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "UObject/Package.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"

namespace
{
	struct FRagdollBone
	{
		const TCHAR* Bone;
		float Radius;  // m
		float Length;  // m, 0: up to the child bone
		float Mass;  // kg
		float Swing;  // degrees, 0: no joint (root)
		float Twist;
	};

	// CharacterVisual.RAGDOLL and RAGDOLL_LIMITS.
	const FRagdollBone Bones[] = {
		{TEXT("hips"), 0.13f, 0.f, 12.f, 0.f, 0.f},
		{TEXT("spine"), 0.12f, 0.f, 9.f, 25.f, 15.f},
		{TEXT("chest"), 0.15f, 0.f, 14.f, 25.f, 15.f},
		{TEXT("head"), 0.1f, 0.22f, 5.f, 40.f, 35.f},
		{TEXT("upper_arm_l"), 0.05f, 0.f, 2.5f, 80.f, 40.f},
		{TEXT("forearm_l"), 0.045f, 0.f, 1.8f, 70.f, 10.f},
		{TEXT("upper_arm_r"), 0.05f, 0.f, 2.5f, 80.f, 40.f},
		{TEXT("forearm_r"), 0.045f, 0.f, 1.8f, 70.f, 10.f},
		{TEXT("thigh_l"), 0.075f, 0.f, 8.f, 60.f, 15.f},
		{TEXT("shin_l"), 0.055f, 0.f, 4.f, 65.f, 5.f},
		{TEXT("thigh_r"), 0.075f, 0.f, 8.f, 60.f, 15.f},
		{TEXT("shin_r"), 0.055f, 0.f, 4.f, 65.f, 5.f},
	};

	FTransform ComponentRef(const FReferenceSkeleton& Ref, int32 Bone)
	{
		FTransform T = FTransform::Identity;
		while (Bone != INDEX_NONE)
		{
			T = T * Ref.GetRefBonePose()[Bone];
			Bone = Ref.GetParentIndex(Bone);
		}
		return T;
	}
}

UPhysicsAsset* UBrecheEditorTools::BuildRagdoll(USkeletalMesh* Mesh, const FString& AssetPath)
{
	if (!Mesh)
	{
		return nullptr;
	}
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();
	const FString Name = FPaths::GetBaseFilename(AssetPath);
	UPackage* Package = CreatePackage(*AssetPath);
	UPhysicsAsset* PA = FindObject<UPhysicsAsset>(Package, *Name);
	const bool bNew = PA == nullptr;
	if (bNew)
	{
		PA = NewObject<UPhysicsAsset>(Package, *Name, RF_Public | RF_Standalone | RF_Transactional);
	}
	PA->SkeletalBodySetups.Reset();
	PA->ConstraintSetup.Reset();

	// Direction (in the bone's space) from a bone to its farthest child, and that distance.
	auto Axis = [&Ref](int32 B, float& OutLen) -> FVector
	{
		OutLen = 0.f;
		FVector Dir = FVector::ZeroVector;
		for (int32 C = 0; C < Ref.GetNum(); ++C)
		{
			if (Ref.GetParentIndex(C) == B)
			{
				const FVector T = Ref.GetRefBonePose()[C].GetTranslation();
				if (T.Size() > OutLen)
				{
					OutLen = T.Size();
					Dir = T.GetSafeNormal();
				}
			}
		}
		if (OutLen <= KINDA_SMALL_NUMBER)
		{
			// A leaf bone (head) continues its parent's line.
			Dir = Ref.GetRefBonePose()[B].GetTranslation().GetSafeNormal();
			if (Dir.IsNearlyZero())
			{
				Dir = FVector::UpVector;
			}
		}
		return Dir;
	};

	TMap<int32, FVector> Dirs;
	for (const FRagdollBone& R : Bones)
	{
		const int32 B = Ref.FindBoneIndex(R.Bone);
		if (B == INDEX_NONE)
		{
			UE_LOG(LogTemp, Warning, TEXT("BuildRagdoll: no bone %s"), R.Bone);
			continue;
		}
		float ChildLen = 0.f;
		const FVector Dir = Axis(B, ChildLen);
		Dirs.Add(B, Dir);
		const float Radius = R.Radius * BRECHE_M;
		const float Len = R.Length > 0.f ? R.Length * BRECHE_M : ChildLen;
		USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transactional);
		Body->BoneName = R.Bone;
		Body->PhysicsType = PhysType_Default;
		FKSphylElem Capsule;
		Capsule.Radius = Radius;
		Capsule.Length = FMath::Max(Len - 2.f * Radius, 1.f);
		Capsule.Center = Dir * Len * 0.5f;
		Capsule.Rotation = FRotationMatrix::MakeFromZ(Dir).Rotator();
		Body->AggGeom.SphylElems.Add(Capsule);
		Body->DefaultInstance.SetMassOverride(R.Mass);
		Body->DefaultInstance.LinearDamping = 0.1f;
		Body->DefaultInstance.AngularDamping = 0.4f;
		PA->SkeletalBodySetups.Add(Body);
	}
	PA->UpdateBodySetupIndexMap();

	// Joints: each body to the nearest ancestor with a body, twist along the bone.
	for (const FRagdollBone& R : Bones)
	{
		const int32 B = Ref.FindBoneIndex(R.Bone);
		if (B == INDEX_NONE || R.Swing <= 0.f)
		{
			continue;
		}
		int32 P = Ref.GetParentIndex(B);
		while (P != INDEX_NONE && PA->FindBodyIndex(Ref.GetBoneName(P)) == INDEX_NONE)
		{
			P = Ref.GetParentIndex(P);
		}
		if (P == INDEX_NONE)
		{
			continue;
		}
		UPhysicsConstraintTemplate* Joint = NewObject<UPhysicsConstraintTemplate>(PA, NAME_None, RF_Transactional);
		FConstraintInstance& CI = Joint->DefaultInstance;
		CI.JointName = R.Bone;
		CI.ConstraintBone1 = R.Bone;
		CI.ConstraintBone2 = Ref.GetBoneName(P);
		const FTransform ChildFrame(FRotationMatrix::MakeFromX(Dirs[B]).ToQuat());
		const FTransform ChildInParent = ComponentRef(Ref, B).GetRelativeTransform(ComponentRef(Ref, P));
		CI.SetRefFrame(EConstraintFrame::Frame1, ChildFrame);
		CI.SetRefFrame(EConstraintFrame::Frame2, ChildFrame * ChildInParent);
		CI.SetAngularSwing1Limit(EAngularConstraintMotion::ACM_Limited, R.Swing);
		CI.SetAngularSwing2Limit(EAngularConstraintMotion::ACM_Limited, R.Swing);
		CI.SetAngularTwistLimit(EAngularConstraintMotion::ACM_Limited, R.Twist);
		CI.SetLinearXLimit(ELinearConstraintMotion::LCM_Locked, 0.f);
		CI.SetLinearYLimit(ELinearConstraintMotion::LCM_Locked, 0.f);
		CI.SetLinearZLimit(ELinearConstraintMotion::LCM_Locked, 0.f);
		CI.SetDisableCollision(true);
		PA->ConstraintSetup.Add(Joint);
	}
	PA->UpdateBodySetupIndexMap();
	PA->UpdateBoundsBodiesArray();
#if WITH_EDITOR
	PA->SetPreviewMesh(Mesh);
#endif
	Mesh->SetPhysicsAsset(PA);
	Mesh->MarkPackageDirty();
	PA->MarkPackageDirty();
	if (bNew)
	{
		FAssetRegistryModule::AssetCreated(PA);
	}
	return PA;
}


UHierarchicalInstancedStaticMeshComponent* UBrecheEditorTools::AddInstances(AActor* Owner, UStaticMesh* Mesh,
	const TArray<FTransform>& Instances, float CullDistance, bool bCastShadow)
{
	if (!Owner || !Mesh)
	{
		return nullptr;
	}
	UHierarchicalInstancedStaticMeshComponent* C = NewObject<UHierarchicalInstancedStaticMeshComponent>(Owner, NAME_None, RF_Transactional);
	C->SetStaticMesh(Mesh);
	C->SetMobility(EComponentMobility::Static);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(bCastShadow);
	C->SetCullDistances(0, int32(CullDistance));
	if (USceneComponent* Root = Owner->GetRootComponent())
	{
		C->SetupAttachment(Root);
	}
	else
	{
		Owner->SetRootComponent(C);
	}
	Owner->AddInstanceComponent(C);
	C->RegisterComponent();
	C->AddInstances(Instances, false, true);
	return C;
}
