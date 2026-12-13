#pragma once

#include "CoreMinimal.h"

class UStaticMesh;
class USoundBase;

/** Looks up and plays what UBrecheSettings lists (the Godot `Assets` autoload's job). */
namespace BrecheAssets
{
	BRECHE_API UStaticMesh* WeaponMesh(FName Id);
	BRECHE_API UStaticMesh* Model(FName Id);
	BRECHE_API USoundBase* Sound(FName Id);

	/** A 3D sound. VolumeDb as in the Godot calls; Range in metres scales the attenuation falloff. */
	BRECHE_API void Play3D(const UObject* WorldContext, FName Id, const FVector& At, float VolumeDb = 0.f, float RangeM = 30.f, float Pitch = 1.f);
	BRECHE_API void Play2D(const UObject* WorldContext, FName Id, float VolumeDb = 0.f, float Pitch = 1.f);

	BRECHE_API void Effect(const UObject* WorldContext, FName Id, const FVector& At, const FRotator& Rot = FRotator::ZeroRotator, float Scale = 1.f);
	/** A bullet hole on `Surface` ("plaster", "wood"...), stuck to `AttachTo` when it moves. */
	BRECHE_API void BulletHole(const UObject* WorldContext, FName Surface, const FVector& At, const FVector& Normal, USceneComponent* AttachTo = nullptr);

	inline float DbToGain(float Db) { return FMath::Pow(10.f, Db / 20.f); }
}
