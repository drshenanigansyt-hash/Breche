#include "Core/BrecheAssets.h"
#include "Core/BrecheSettings.h"
#include "Core/BrecheTypes.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraFunctionLibrary.h"
#include "Sound/SoundAttenuation.h"
#include "Components/DecalComponent.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/PointLight.h"
#include "Engine/World.h"

namespace
{
	template <typename T>
	T* Find(const TMap<FName, TSoftObjectPtr<T>>& Map, FName Id)
	{
		const TSoftObjectPtr<T>* Ptr = Map.Find(Id);
		return Ptr ? Ptr->LoadSynchronous() : nullptr;
	}
}

UStaticMesh* BrecheAssets::WeaponMesh(FName Id) { return Find(UBrecheSettings::Get()->WeaponMeshes, Id); }
UStaticMesh* BrecheAssets::Model(FName Id) { return Find(UBrecheSettings::Get()->Models, Id); }
USoundBase* BrecheAssets::Sound(FName Id) { return Find(UBrecheSettings::Get()->Sounds, Id); }

void BrecheAssets::Play3D(const UObject* WorldContext, FName Id, const FVector& At, float VolumeDb, float RangeM, float Pitch)
{
	USoundBase* S = Sound(Id);
	if (!S || !WorldContext)
	{
		return;
	}
	// The attenuation asset (with occlusion) is authored once; each sound stretches its falloff to its range.
	UAudioComponent* C = UGameplayStatics::SpawnSoundAtLocation(WorldContext, S, At, FRotator::ZeroRotator, DbToGain(VolumeDb), Pitch);
	if (C)
	{
		if (USoundAttenuation* Att = UBrecheSettings::Get()->DefaultAttenuation.LoadSynchronous())
		{
			FSoundAttenuationSettings Settings = Att->Attenuation;
			Settings.FalloffDistance = RangeM * BRECHE_M;
			C->AdjustAttenuation(Settings);
		}
	}
}

void BrecheAssets::Play2D(const UObject* WorldContext, FName Id, float VolumeDb, float Pitch)
{
	if (USoundBase* S = Sound(Id))
	{
		UGameplayStatics::PlaySound2D(WorldContext, S, DbToGain(VolumeDb), Pitch);
	}
}

void BrecheAssets::Effect(const UObject* WorldContext, FName Id, const FVector& At, const FRotator& Rot, float Scale)
{
	const FString EffectName = Id.ToString();
	if (EffectName.StartsWith(TEXT("muzzle_")))
	{
		// The same stock white Niagara burst was assigned to every muzzle. A tiny,
		// short-lived warm light keeps the flash local and casts no extra shadows.
		if (UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
			World && World->GetNetMode() != NM_DedicatedServer)
		{
			if (APointLight* Flash = World->SpawnActor<APointLight>(At, FRotator::ZeroRotator))
			{
				UPointLightComponent* Light = CastChecked<UPointLightComponent>(Flash->GetLightComponent());
				Light->SetMobility(EComponentMobility::Movable);
				Light->SetCastShadows(false);
				Light->SetAttenuationRadius(135.f);
				Light->SetLightColor(FLinearColor(1.f, 0.53f, 0.22f));
				Light->SetIntensity(22.f);
				Flash->SetLifeSpan(0.045f);
			}
		}
		return;
	}
	// The imported Niagara placeholders are the same white blast on every surface.
	// Keep the material-specific marks and sounds until there are authored particles.
	if (EffectName.StartsWith(TEXT("impact_")) || Id == FName(TEXT("blood")))
	{
		return;
	}
	if (UNiagaraSystem* Fx = Find(UBrecheSettings::Get()->Effects, Id))
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(WorldContext, Fx, At, Rot, FVector(Scale));
	}
}

void BrecheAssets::BulletHole(const UObject* WorldContext, FName Surface, const FVector& At, const FVector& Normal, USceneComponent* AttachTo)
{
	UMaterialInterface* Mat = Find(UBrecheSettings::Get()->HoleDecals, Surface);
	if (!Mat)
	{
		return;
	}
	const FVector Size(1.f, 3.f, 3.f);  // depth, then the hole's size in cm
	const FRotator Rot = (-Normal).Rotation();
	UDecalComponent* D = AttachTo
		? UGameplayStatics::SpawnDecalAttached(Mat, Size, AttachTo, NAME_None, At, Rot, EAttachLocation::KeepWorldPosition, 60.f)
		: UGameplayStatics::SpawnDecalAtLocation(WorldContext, Mat, Size, At, Rot, 60.f);
	if (D)
	{
		D->SetFadeScreenSize(0.001f);
	}
}
