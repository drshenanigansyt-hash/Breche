#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "BrecheEditorTools.generated.h"

class USkeletalMesh;
class UPhysicsAsset;

/** Content setup the editor scripts (unreal/Tools/*.py) call: what Python cannot build on its own. */
UCLASS()
class BRECHE_API UBrecheEditorTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * The operator's ragdoll as in CharacterVisual.RAGDOLL (scripts/actors/character_visual.gd): a capsule
	 * per listed bone (radius, length to the child bone or given, mass), joints with the Godot swing and
	 * twist limits, the other bones riding along. Creates or refills the asset at `AssetPath` (package path,
	 * e.g. /Game/Breche/Characters/Operator/PHYS_Operator) and assigns it to the mesh; the caller saves both.
	 */
	UFUNCTION(BlueprintCallable, Category = "Brèche|Editor")
	static UPhysicsAsset* BuildRagdoll(USkeletalMesh* Mesh, const FString& AssetPath);
};
