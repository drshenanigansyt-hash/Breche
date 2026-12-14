#include "Actors/BrecheDoor.h"
#include "Actors/BrecheBot.h"
#include "Core/BrecheAssets.h"
#include "Core/BrecheGameMode.h"
#include "Components/DecalComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	// door.glb before fitting (cm): leaf along X, height along Z, thickness along Y.
	constexpr float ModelW = 90.f;
	constexpr float ModelH = 200.f;
}

ABrecheDoor::ABrecheDoor()
{
	PrimaryActorTick.bCanEverTick = true;
	Hinge = CreateDefaultSubobject<USceneComponent>("Hinge");
	RootComponent = Hinge;
	Leaf = CreateDefaultSubobject<USceneComponent>("Leaf");
	Leaf->SetupAttachment(Hinge);
	Leaf->SetMobility(EComponentMobility::Movable);
	// One mesh: Codex imports door.glb as a single static mesh with the handles on it, and
	// sockets "Handle" if it splits them. The leaf scales to the doorway.
	LeafMesh = CreateDefaultSubobject<UStaticMeshComponent>("LeafMesh");
	LeafMesh->SetupAttachment(Leaf);
	LeafMesh->SetCollisionProfileName("NoCollision");
	LeafMesh->SetMobility(EComponentMobility::Movable);
	LeafMesh->SetCanEverAffectNavigation(false);

	// Interchange's box for the visual mesh includes the handles. Block only
	// with the 3.4 cm leaf, leaving the authored clearance around the jambs.
	SlabCollision = CreateDefaultSubobject<UBoxComponent>("SlabCollision");
	SlabCollision->SetupAttachment(Leaf);
	SlabCollision->SetMobility(EComponentMobility::Movable);
	SlabCollision->SetCollisionProfileName("BrecheDoor");
	SlabCollision->SetCanEverAffectNavigation(false);
	SlabCollision->SetGenerateOverlapEvents(false);
}

void ABrecheDoor::OnConstruction(const FTransform& Xf)
{
	Super::OnConstruction(Xf);
	if (!LeafMesh->GetStaticMesh())
	{
		LeafMesh->SetStaticMesh(BrecheAssets::Model("door"));
	}
	FitLeaf();
}

void ABrecheDoor::FitLeaf()
{
	LeafMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LeafMesh->SetRelativeScale3D(FVector(Width / ModelW, 1.f, Height / ModelH));
	SlabCollision->SetRelativeLocation(FVector(Width * 0.5f, 0.f, Height * 0.5f));
	SlabCollision->SetBoxExtent(FVector(Width * 0.5f, 1.7f, Height * 0.5f));
}

void ABrecheDoor::BeginPlay()
{
	Super::BeginPlay();
	FitLeaf();
	RestoreForRound();
}

FVector ABrecheDoor::Center() const
{
	return GetActorTransform().TransformPosition(FVector(Width * 0.5f, 0, 100.f));
}

void ABrecheDoor::SetAngle(float A)
{
	Angle = A;
	Leaf->SetRelativeRotation(FRotator(0, A * Swing, 0));
}

void ABrecheDoor::SetOpen(bool bInOpen, bool bInstantly)
{
	if (bBroken || bInOpen == bOpen)
	{
		return;
	}
	bOpen = bInOpen;
	AngleTarget = bOpen ? OpenAngle : 0.f;
	if (bInstantly)
	{
		SetAngle(AngleTarget);
		return;
	}
	BrecheAssets::Play3D(this, bOpen ? "door_open" : "door_close", Center(), -2.f, 26.f);
	if (ABrecheGameMode* G = Cast<ABrecheGameMode>(UGameplayStatics::GetGameMode(this)))
	{
		G->MakeNoise(Center(), 10.f, nullptr);
	}
}

void ABrecheDoor::Tick(float Dt)
{
	Super::Tick(Dt);
	if (bBroken)
	{
		return;
	}
	if (!FMath::IsNearlyEqual(Angle, AngleTarget, 0.01f))
	{
		// Sine ease-out like the Godot tween: fast first, settling at the end.
		const float Step = OpenAngle / SwingTime * Dt * FMath::Max(0.25f, FMath::Abs(AngleTarget - Angle) / OpenAngle * 1.6f);
		SetAngle(FMath::FInterpConstantTo(Angle, AngleTarget, 1.f, Step));
	}
	// Bots walking up to a closed door open it.
	Check -= Dt;
	if (Check > 0.f || bOpen)
	{
		return;
	}
	Check = 0.2f;
	ABrecheGameMode* G = Cast<ABrecheGameMode>(UGameplayStatics::GetGameMode(this));
	if (!G)
	{
		return;
	}
	const FVector C = Center();
	for (ABrecheCombatant* B : G->Combatants)
	{
		if (Cast<ABrecheBot>(B) && B->bAlive && FVector::Dist2D(B->GetActorLocation(), C) < 125.f && FMath::Abs(B->GetActorLocation().Z - C.Z) < 120.f)
		{
			SetOpen(true);
			return;
		}
	}
}

bool ABrecheDoor::BulletHit(const FHitResult& Hit, const FVector& Dir, float Damage, float WallDamage, ABrecheCombatant* By)
{
	// Thin wood: the bullet goes through, a little weaker, and leaves a hole.
	BrecheAssets::BulletHole(this, "wood", Hit.ImpactPoint, Hit.ImpactNormal, LeafMesh);
	BrecheAssets::Effect(this, "impact_wood", Hit.ImpactPoint, Hit.ImpactNormal.Rotation());
	Health -= Damage * 0.25f;
	if (Health <= 0.f)
	{
		BreakApart();
	}
	return true;
}

void ABrecheDoor::MeleeHit(const FHitResult& Hit, const FVector& Dir, ABrecheCombatant* By)
{
	// A kick: bursts a closed door open, splinters it after a few.
	Health -= 34.f;
	if (Health <= 0.f)
	{
		BreakApart();
		return;
	}
	BrecheAssets::Play3D(this, "wood_break", Center(), -6.f, 30.f);
	SetOpen(true);
}

void ABrecheDoor::Blast(const FVector& Origin, float Power)
{
	if (Power > 0.2f)
	{
		BreakApart();
	}
}

void ABrecheDoor::BreakApart()
{
	if (bBroken || IsActorBeingDestroyed())
	{
		return;
	}
	const FVector C = Center();
	BrecheAssets::Effect(this, "burst_wood", C);
	BrecheAssets::Effect(this, "dust", C);
	BrecheAssets::Play3D(this, "wood_break", C, 2.f, 40.f);
	// The level persists across rounds. Keep the authored actor so it can be restored.
	bBroken = true;
	SetActorEnableCollision(false);
	SetActorHiddenInGame(true);
	SetActorTickEnabled(false);
}

void ABrecheDoor::RestoreForRound()
{
	// Any impact marks attached to the leaf belong to the previous round.
	TArray<USceneComponent*> Attached;
	LeafMesh->GetChildrenComponents(false, Attached);
	for (USceneComponent* Child : Attached)
	{
		if (UDecalComponent* Decal = Cast<UDecalComponent>(Child))
		{
			Decal->DestroyComponent();
		}
	}

	Health = 100.f;
	Check = 0.f;
	bBroken = false;
	bOpen = bStartOpen;
	AngleTarget = bOpen ? OpenAngle : 0.f;
	SetAngle(AngleTarget);
	SetActorHiddenInGame(false);
	SetActorEnableCollision(true);
	SetActorTickEnabled(true);
}
