#include "Core/BrecheSceneLook.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/PointLight.h"
#include "Engine/SpotLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Math/RandomStream.h"

namespace
{
	const FName DustTag(TEXT("BrecheRoomDust"));
	const FName TunedLightTag(TEXT("BrecheReferenceLight"));

	void TuneRoomLights(UWorld* World)
	{
		auto Tune = [](AActor* Owner, UPointLightComponent* Light, bool bCeiling)
		{
			if (!Light || Owner->ActorHasTag(TunedLightTag) || Light->AttenuationRadius > 2200.f) return;
			Owner->Tags.Add(TunedLightTag);
			const FLinearColor Authored = Light->GetLightColor();
			const float Neutral = FMath::Max3(Authored.R, Authored.G, Authored.B);
			Light->SetLightColor(FMath::Lerp(Authored, FLinearColor(Neutral, Neutral, Neutral, 1.f),
				bCeiling ? 0.32f : 0.18f), true);
			Light->SetIntensity(Light->Intensity * (bCeiling ? 0.80f : 0.57f));
			Light->SetSourceRadius(bCeiling ? 21.f : 14.f);
		};
		for (TActorIterator<ASpotLight> It(World); It; ++It)
		{
			auto* Light = It->FindComponentByClass<USpotLightComponent>();
			if (Light && Light->GetForwardVector().Z < -0.75f) Tune(*It, Light, true);
		}
		for (TActorIterator<APointLight> It(World); It; ++It)
		{
			// Only tune the map's authored local fixtures; don't touch short-lived gameplay lights.
			if (It->GetLifeSpan() <= 0.f && It->IsNetStartupActor())
			{
				Tune(*It, Cast<UPointLightComponent>(It->GetLightComponent()), false);
			}
		}
	}

	void ApplyDust(UWorld* World, bool bVisible)
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (It->ActorHasTag(DustTag))
			{
				It->SetActorHiddenInGame(!bVisible);
				return;
			}
		}
		if (!bVisible || World->GetNetMode() == NM_DedicatedServer) return;

		auto* Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
		auto* Mat = LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Game/Breche/VisualFX/M_RoomMote.M_RoomMote"));
		if (!Mesh || !Mat) return; // A missing cosmetic asset never interrupts a match.

		TArray<FVector> Sources;
		for (TActorIterator<ASpotLight> It(World); It; ++It)
		{
			const USpotLightComponent* Light = It->FindComponentByClass<USpotLightComponent>();
			if (Light && Light->CastShadows && Light->GetForwardVector().Z < -0.75f)
			{
				Sources.Add(Light->GetComponentLocation());
			}
		}
		Sources.Sort([](const FVector& A, const FVector& B)
		{
			if (A.X != B.X) return A.X < B.X;
			if (A.Y != B.Y) return A.Y < B.Y;
			return A.Z < B.Z;
		});
		if (Sources.IsEmpty()) return;

		AActor* Holder = World->SpawnActor<AActor>();
		if (!Holder) return;
		Holder->Tags.Add(DustTag);
		auto* Batch = NewObject<UInstancedStaticMeshComponent>(Holder);
		Holder->SetRootComponent(Batch);
		Holder->AddInstanceComponent(Batch);
		Batch->SetStaticMesh(Mesh);
		Batch->SetMaterial(0, Mat);
		Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Batch->SetCanEverAffectNavigation(false);
		Batch->SetCastShadow(false);
		Batch->bAffectDistanceFieldLighting = false;
		Batch->bVisibleInRayTracing = false;
		Batch->SetCullDistances(750, 1300);
		Batch->SetBoundsScale(1.15f);
		Batch->NumCustomDataFloats = 1;
		Batch->RegisterComponent();
		FRandomStream Random(48107);
		for (const FVector& Source : Sources)
		{
			for (int I = 0; I < 14; ++I)
			{
				const FVector Offset(Random.FRandRange(-110.f, 110.f), Random.FRandRange(-110.f, 110.f),
					Random.FRandRange(-215.f, -35.f));
				const FRotator Rotation(Random.FRandRange(-70.f, 70.f), Random.FRandRange(0.f, 360.f),
					Random.FRandRange(-70.f, 70.f));
				const float Scale = Random.FRandRange(.0055f, .011f);
				const int32 Instance = Batch->AddInstance(FTransform(Rotation, Source + Offset, FVector(Scale)));
				Batch->SetCustomDataValue(Instance, 0, Random.FRand(), false);
			}
		}
		Batch->MarkRenderStateDirty();
		UE_LOG(LogTemp, Display, TEXT("BRECHE_VISUAL room_motes=%d rooms=%d"), Batch->GetInstanceCount(), Sources.Num());
	}
}

void BrecheSceneLook::Apply(UWorld* World, int Quality)
{
	if (!World || !World->IsGameWorld()) return;
	const FString Map = World->GetMapName();
	if (!Map.EndsWith(TEXT("Pavillon")) && !Map.EndsWith(TEXT("RivieraPreview"))) return;

	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
	{
		if (!It->bUnbound) continue;
		FPostProcessSettings& S = It->Settings;
		// Avoid sharpening the old artificial grain and colored edges. Keep the art's actual detail.
		S.bOverride_FilmGrainIntensity = true;
		S.FilmGrainIntensity = 0.f;
		S.bOverride_SceneFringeIntensity = true;
		S.SceneFringeIntensity = 0.f;
		S.bOverride_VignetteIntensity = true;
		S.VignetteIntensity = 0.13f;
		S.bOverride_BloomIntensity = true;
		S.BloomIntensity = 0.33f;
		// Preserve the Godot reference's warm lamps without losing floors and casings to hot spots.
		S.bOverride_LocalExposureHighlightContrastScale = true;
		S.LocalExposureHighlightContrastScale = 0.68f;
		S.bOverride_LocalExposureShadowContrastScale = true;
		S.LocalExposureShadowContrastScale = 0.87f;
		S.bOverride_LocalExposureDetailStrength = true;
		S.LocalExposureDetailStrength = 1.f;
	}
	TuneRoomLights(World);
	ApplyDust(World, Quality >= 1);
}
