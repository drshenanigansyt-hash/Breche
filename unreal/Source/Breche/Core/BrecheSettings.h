#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "BrecheSettings.generated.h"

class USoundBase;
class UNiagaraSystem;
class UMaterialInterface;
class USkeletalMesh;
class UStaticMesh;
class UAnimInstance;

/**
 * Every asset the C++ code uses, by name: Project Settings > Game > Brèche. The code never hardcodes a
 * content path; a missing entry is skipped (no sound, no effect), so the game runs before everything is
 * imported. Keys match the Godot names: sounds as in tools/gen_sounds.py ("shot_rifle", "step_wood"...),
 * weapons by catalog id ("fa9"...), effects by kind ("impact_plaster", "muzzle_rifle"...).
 */
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Brèche"))
class BRECHE_API UBrecheSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UBrecheSettings() { CategoryName = TEXT("Game"); }

	static const UBrecheSettings* Get() { return GetDefault<UBrecheSettings>(); }

	// --- controls
	/** Movement on ZQSD and lean on A/E (French keyboard); false: WASD and Q/E. */
	UPROPERTY(Config, EditAnywhere, Category = "Controls")
	bool bAzerty = true;

	UPROPERTY(Config, EditAnywhere, Category = "Controls")
	float MouseSensitivity = 0.12f;

	/** Vertical field of view, as in the Godot options (the horizontal one follows the window shape). */
	UPROPERTY(Config, EditAnywhere, Category = "Controls")
	float VerticalFov = 85.f;

	// --- characters
	/** operator.glb: body, every Head_<look> and Gear_<look> on one skeleton. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftObjectPtr<USkeletalMesh> OperatorMesh;

	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftClassPtr<UAnimInstance> OperatorAnimClass;

	/** fp_arms.glb. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftObjectPtr<USkeletalMesh> ArmsMesh;

	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftClassPtr<UAnimInstance> ArmsAnimClass;

	// --- weapons, gadgets, props
	/** w_<id>.glb by catalog id. Sockets Muzzle, Sight, Eject (the Muzzle_<id>... empties). */
	UPROPERTY(Config, EditAnywhere, Category = "Models")
	TMap<FName, TSoftObjectPtr<UStaticMesh>> WeaponMeshes;

	/** Other models by Godot id: "door", "smoke", "frag", "breach"... */
	UPROPERTY(Config, EditAnywhere, Category = "Models")
	TMap<FName, TSoftObjectPtr<UStaticMesh>> Models;

	// --- sound and effects
	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TMap<FName, TSoftObjectPtr<USoundBase>> Sounds;

	/** Attenuation (with occlusion) used by every 3D sound unless it has its own. */
	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TSoftObjectPtr<class USoundAttenuation> DefaultAttenuation;

	UPROPERTY(Config, EditAnywhere, Category = "Effects")
	TMap<FName, TSoftObjectPtr<UNiagaraSystem>> Effects;

	/** Bullet hole decals by surface: "plaster", "wood", "tile", "masonry", "metal". */
	UPROPERTY(Config, EditAnywhere, Category = "Effects")
	TMap<FName, TSoftObjectPtr<UMaterialInterface>> HoleDecals;
};
