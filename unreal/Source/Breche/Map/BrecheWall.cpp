#include "Map/BrecheWall.h"

#include "Map/BrecheWallSkin.h"
#include "Core/BrecheAssets.h"
#include "ProceduralMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NavigationSystem.h"
#include "Navigation/NavLinkProxy.h"
#include "AI/Navigation/NavLinkDefinition.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Misc/App.h"
#include "UObject/ConstructorHelpers.h"

// Port of scripts/map/destructible.gd. Floor rubble is cosmetic and does not simulate physics.

namespace
{
	const FIntPoint SupportNeighbors[] = {FIntPoint(-1, 0), FIntPoint(1, 0), FIntPoint(0, 1), FIntPoint(0, -1)};

	/** Smooth noise around a hole (about +-0.15), so its outline is irregular without notches. */
	double Ragged(double Angle, const FVector& Phase)
	{
		return 0.07 * FMath::Sin(2.0 * Angle + Phase.X) + 0.05 * FMath::Sin(5.0 * Angle + Phase.Y) + 0.03 * FMath::Sin(9.0 * Angle + Phase.Z);
	}
}

ABrecheWall::ABrecheWall()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	Skin = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Skin"));
	Skin->bUseAsyncCooking = false;  // a breach is walkable and shootable on the same frame
	Skin->bUseComplexAsSimpleCollision = true;
	Skin->SetCollisionProfileName("BlockAll");
	Skin->SetCanEverAffectNavigation(true);
	RootComponent = Skin;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	RubbleMesh = Cube.Object;
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RubbleBase(
		TEXT("/Game/Breche/Materials/M_Grey.M_Grey"));
	RubbleMaterial = RubbleBase.Object;
}

void ABrecheWall::OnConstruction(const FTransform& Xf)
{
	Super::OnConstruction(Xf);
	Init();
}

void ABrecheWall::BeginPlay()
{
	Super::BeginPlay();
	Init();
}

void ABrecheWall::Init()
{
	Cols = FMath::Max(1, FMath::RoundToInt32(WidthM / CellM));
	Rows = FMath::Max(1, FMath::RoundToInt32(HeightM / CellM));
	CellW = WidthM / Cols;
	CellH = HeightM / Rows;
	switch (Kind)
	{
	case EBrecheWallKind::Exterior: MaxCellHp = 6.f; break;
	case EBrecheWallKind::Barricade: MaxCellHp = 1.f; break;
	case EBrecheWallKind::Floor: MaxCellHp = 4.f; break;
	default: MaxCellHp = 3.f; break;
	}
	Skin->SetCollisionProfileName(Kind == EBrecheWallKind::Barricade ? FName("BrecheDoor") : FName("BlockAll"));
	bReinforced = false;
	MetalSide = 0.f;
	CutShapes.Reset();
	CutCells.Reset();
	Dents.Reset();
	bHasPhase = false;
	Alive = 0;
	Hp.SetNum(Cols * Rows);
	for (int32 R = 0; R < Rows; ++R)
	{
		for (int32 C = 0; C < Cols; ++C)
		{
			const int32 I = R * Cols + C;
			const FVector2D Center((C + 0.5) * CellW, (R + 0.5) * CellH);
			bool bOpen = false;
			for (const FBox2D& O : Openings)
			{
				if (O.IsInside(Center))
				{
					bOpen = true;
					break;
				}
			}
			Hp[I] = bOpen ? -1.f : MaxCellHp;
			Alive += bOpen ? 0 : 1;
		}
	}
	Rebuild();
}

FVector ABrecheWall::ToPanel(const FVector& World) const
{
	const FVector L = GetActorTransform().InverseTransformPosition(World) / 100.0;
	return FVector(L.X, L.Z, L.Y);
}

FVector ABrecheWall::FromPanel(const FVector& Panel) const
{
	return GetActorTransform().TransformPosition(FVector(Panel.X, Panel.Z, Panel.Y) * 100.0);
}

FVector ABrecheWall::Front() const
{
	return GetActorTransform().TransformVectorNoScale(FVector(0, 1, 0)).GetSafeNormal();
}

double ABrecheWall::NoiseSeed() const
{
	// Godot uses the panel position (Godot axes, metres): same seed, same outlines.
	const FVector G = FVector(GetActorLocation().X, GetActorLocation().Z, GetActorLocation().Y) / 100.0;
	return (bHasPhase ? FracturePhase : 0.0) + G.X * 1.37 + G.Y * 2.9 + G.Z * 0.71;
}

void ABrecheWall::Rebuild()
{
	FBrecheWallSkin S;
	if (Alive > 0)
	{
		S.Build(Hp, Cols, Rows, FVector2D(CellW, CellH), ThicknessM, NoiseSeed(), int32(Kind), MetalSide, CutShapes, CutCells, Dents);
	}
	Skin->ClearAllMeshSections();
	// Godot panel frame (metres, right-handed) to the actor (centimetres, Y and Z swapped): the swap
	// mirrors the triangles, so each one is wound the other way round (checked on the renders: kept in
	// Godot's order, each wall shows its far face).
	auto Section = [&](int32 Index, int32 From, int32 To, bool bCollision)
	{
		if (To <= From)
		{
			return;
		}
		TArray<FVector> V;
		TArray<FVector> N;
		TArray<FLinearColor> C;
		TArray<int32> T;
		V.Reserve(To - From);
		N.Reserve(To - From);
		C.Reserve(To - From);
		T.Reserve(To - From);
		for (int32 I = From; I < To; ++I)
		{
			const FVector& P = S.Verts[I];
			const FVector& Nm = S.Norms[I];
			V.Add(FVector(P.X, P.Z, P.Y) * 100.0);
			N.Add(FVector(Nm.X, Nm.Z, Nm.Y));
			C.Add(S.Colors[I]);
		}
		for (int32 I = 0; I < To - From; I += 3)
		{
			T.Add(I);
			T.Add(I + 2);
			T.Add(I + 1);
		}
		Skin->CreateMeshSection_LinearColor(Index, V, T, N, {}, C, {}, bCollision);
		Skin->SetMaterial(Index, Mid ? Mid.Get() : Material.Get());
	};
	Section(0, 0, S.SolidCount, true);
	Section(1, S.SolidCount, S.Verts.Num(), false);  // studs: drawn, no collision (as in Godot)
	Skin->SetCollisionEnabled(S.SolidCount > 0 ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	if (UWorld* World = GetWorld(); World && World->IsGameWorld())
	{
		// New collision for the navmesh octree, then the tiles around the panel are generated again.
		UNavigationSystemV1::UpdateComponentInNavOctree(*Skin);
		if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
		{
			Nav->AddDirtyArea(Skin->Bounds.GetBox().ExpandBy(60.0), ENavigationDirtyFlag::All, "BrecheWall");
		}
	}
}

FVector ABrecheWall::CellCenter(int32 I) const
{
	return FVector((I % Cols + 0.5f) * CellW, (I / Cols + 0.5f) * CellH, 0.0);
}

int32 ABrecheWall::CellAt(const FVector& P) const
{
	const int32 C = FMath::Clamp(FMath::FloorToInt32(P.X / CellW), 0, Cols - 1);
	const int32 R = FMath::Clamp(FMath::FloorToInt32(P.Y / CellH), 0, Rows - 1);
	return R * Cols + C;
}

float ABrecheWall::IntactRatio() const
{
	int32 Total = 0;
	for (const float V : Hp)
	{
		Total += V != -1.f ? 1 : 0;
	}
	return float(Alive) / FMath::Max(Total, 1);
}

FName ABrecheWall::DebrisKind() const
{
	if (bReinforced)
	{
		return "metal";
	}
	switch (Kind)
	{
	case EBrecheWallKind::Exterior: return "masonry";
	case EBrecheWallKind::Barricade:
	case EBrecheWallKind::Floor: return "wood";
	default: return "plaster";
	}
}

bool ABrecheWall::BulletHit(const FHitResult& Hit, const FVector& Dir, float Damage, float WallDamage, ABrecheCombatant* By)
{
	// Godot's bullet_hit: WallDamage is what a bullet does to a wall.
	const FVector P = Hit.ImpactPoint;
	const FVector N = Hit.ImpactNormal.IsNearlyZero() ? -Dir : FVector(Hit.ImpactNormal);
	if (bReinforced)
	{
		Spark(P, N);
		return false;
	}
	const FVector Local = ToPanel(P + Dir.GetSafeNormal() * 2.0);
	int32 I = CellAt(Local);
	if (Hp[I] <= 0.f)
	{
		I = SolidNear(Local);  // a drawn edge sticking into a hole belongs to the nearest standing cell
		if (I < 0)
		{
			return true;
		}
	}
	// Part of the hit cracks the cells around it, so a burst in one spot opens one bigger hole.
	TArray<int32> Broken;
	for (const FIntPoint& Side : SupportNeighbors)
	{
		const int32 X = I % Cols + Side.X;
		const int32 Y = I / Cols + Side.Y;
		if (X < 0 || Y < 0 || X >= Cols || Y >= Rows || Hp[Y * Cols + X] <= 0.f)
		{
			continue;
		}
		float& H = Hp[Y * Cols + X];
		H -= WallDamage * BulletSplash;
		if (H <= 0.f)
		{
			H = 0.001f;
			Broken.Add(Y * Cols + X);
		}
	}
	const FName Debris = DebrisKind();
	if (Hp[I] <= WallDamage)
	{
		Broken.Add(I);
	}
	else
	{
		Hp[I] -= WallDamage;
		const bool bDeep = Hp[I] <= MaxCellHp * 0.49f;
		const float Facing = FVector::DotProduct(N, Front());
		if (bDeep && Kind == EBrecheWallKind::Wall && FMath::Abs(Facing) > 0.95f)
		{
			// A bowl in the plaster, drawn by the skin.
			FVector Pos = ToPanel(P);
			Pos.Z = FMath::Sign(Facing) * ThicknessM * 0.5;
			Dents.Add(I, Pos);
			Rebuild();
		}
		else
		{
			BrecheAssets::BulletHole(this, Debris, P, N, Skin);
		}
		if (bDeep)
		{
			BrecheAssets::Effect(this, "dust", P + N * 4.0, N.Rotation(), 0.3f);
		}
		BrecheAssets::Effect(this, *FString::Printf(TEXT("impact_%s"), *Debris.ToString()), P, N.Rotation());
	}
	if (Broken.Num() > 0)
	{
		RemoveCells(Broken, P, -Dir);
	}
	return true;
}

void ABrecheWall::MeleeHit(const FHitResult& Hit, const FVector& Dir, ABrecheCombatant* By)
{
	const FVector P = Hit.ImpactPoint;
	if (Kind == EBrecheWallKind::Barricade)
	{
		Cut(P, 0.5f, 0.8f);
	}
	else if (Kind != EBrecheWallKind::Exterior)
	{
		const float R = FMath::FRandRange(0.2f, 0.32f);  // round hole, grows into a hole already there
		Cut(P, R, R * 1.1f);
	}
	else
	{
		const float R = FMath::FRandRange(0.12f, 0.18f);
		Cut(P, R, R);
	}
}

void ABrecheWall::Blast(const FVector& Origin, float Power)
{
	BlastRadius(Origin, 1.3f * Power);
}

int32 ABrecheWall::Cut(const FVector& WorldCenter, float HalfWM, float HalfHM, bool bHard)
{
	if (bReinforced && !bHard)
	{
		Spark(WorldCenter, Front());
		return 0;
	}
	const FVector Lc = ToPanel(WorldCenter);
	// Sampled once per panel so later damage cannot move an existing fracture.
	if (!bHasPhase)
	{
		FracturePhase = FMath::FRandRange(-32.0, 32.0);
		bHasPhase = true;
	}
	const FVector2D Extent(FMath::Max(HalfWM, CellW * 0.52f), FMath::Max(HalfHM, CellH * 0.52f));
	const FBox2D Shape(FVector2D(Lc.X, Lc.Y) - Extent, FVector2D(Lc.X, Lc.Y) + Extent);
	TArray<int32> HitCells;
	for (int32 I = 0; I < Hp.Num(); ++I)
	{
		if (Hp[I] <= 0.f)
		{
			continue;
		}
		const FVector Cc = CellCenter(I);
		if (FBrecheWallSkin::CutDistance(FVector2D(Cc.X, Cc.Y), Shape, int32(Kind), NoiseSeed()) <= 0.0)
		{
			HitCells.Add(I);
		}
	}
	if (HitCells.Num() > 0 && CutShapes.Num() < 12)
	{
		CutShapes.Add(Shape);
		CutCells.Append(HitCells);
	}
	if (HitCells.Num() > 0)
	{
		if (bHard && bReinforced)
		{
			// The torn sheet glows and cools down in 3.8 s.
			EdgeHeat = 1.f;
			SetActorTickEnabled(true);
			BrecheAssets::Play3D(this, "debris_metal", WorldCenter, 2.f, 50.f);
		}
		RemoveCells(HitCells, WorldCenter, Front());
	}
	return HitCells.Num();
}

int32 ABrecheWall::BlastRadius(const FVector& WorldCenter, float RadiusM)
{
	if (bReinforced)
	{
		return 0;
	}
	const FVector Lc = ToPanel(WorldCenter);
	if (FMath::Abs(Lc.Z) > RadiusM)
	{
		return 0;
	}
	const double R = FMath::Sqrt(RadiusM * RadiusM - Lc.Z * Lc.Z);
	const FVector Phase = FVector(FMath::FRand(), FMath::FRand(), FMath::FRand()) * UE_TWO_PI;
	TArray<int32> HitCells;
	for (int32 I = 0; I < Hp.Num(); ++I)
	{
		if (Hp[I] <= 0.f)
		{
			continue;
		}
		const FVector Cc = CellCenter(I);
		const FVector2D Off(Cc.X - Lc.X, Cc.Y - Lc.Y);
		const double T = Off.Size() / FMath::Max(R * (1.0 + 1.4 * Ragged(FMath::Atan2(Off.Y, Off.X), Phase)), 0.01);
		if (T >= 1.0)
		{
			continue;
		}
		// Blown out near the centre, cracked (weaker) towards the edge.
		Hp[I] -= MaxCellHp * 3.5f * float(1.0 - T);
		if (Hp[I] <= 0.f)
		{
			Hp[I] = 0.001f;
			HitCells.Add(I);
		}
	}
	if (HitCells.Num() > 0)
	{
		RemoveCells(HitCells, WorldCenter, Front());
	}
	return HitCells.Num();
}

int32 ABrecheWall::SolidNear(const FVector& Local) const
{
	const int32 Cx = FMath::Clamp(FMath::FloorToInt32(Local.X / CellW), 0, Cols - 1);
	const int32 Cy = FMath::Clamp(FMath::FloorToInt32(Local.Y / CellH), 0, Rows - 1);
	int32 Best = -1;
	double BestD = TNumericLimits<double>::Max();
	for (int32 Dy = -1; Dy <= 1; ++Dy)
	{
		for (int32 Dx = -1; Dx <= 1; ++Dx)
		{
			const int32 X = Cx + Dx;
			const int32 Y = Cy + Dy;
			if (X < 0 || Y < 0 || X >= Cols || Y >= Rows || Hp[Y * Cols + X] <= 0.f)
			{
				continue;
			}
			const double D = FVector2D((X + 0.5) * CellW - Local.X, (Y + 0.5) * CellH - Local.Y).SizeSquared();
			if (D < BestD)
			{
				BestD = D;
				Best = Y * Cols + X;
			}
		}
	}
	return Best;
}

void ABrecheWall::DestroyAll()
{
	TArray<int32> HitCells;
	for (int32 I = 0; I < Hp.Num(); ++I)
	{
		if (Hp[I] > 0.f)
		{
			HitCells.Add(I);
		}
	}
	if (HitCells.Num() > 0)
	{
		RemoveCells(HitCells, FromPanel(FVector(WidthM * 0.5, HeightM * 0.5, 0)), Front());
	}
}

void ABrecheWall::Restore()
{
	for (const auto& Entry : FloorRubble)
	{
		Entry.Value->ClearInstances();
	}
	EdgeHeat = 0.f;
	SetActorTickEnabled(false);
	if (Mid)
	{
		Mid->SetScalarParameterValue("Reinforced", 0.f);
		Mid->SetScalarParameterValue("EdgeHeat", 0.f);
	}
	for (ANavLinkProxy* L : Links)
	{
		if (IsValid(L))
		{
			L->Destroy();
		}
	}
	Links.Reset();
	NavHoles.Reset();
	bFloorOpened = false;
	Init();
}

bool ABrecheWall::CanReinforce() const
{
	return bReinforceable && !bReinforced && IntactRatio() > 0.9f;
}

void ABrecheWall::Reinforce(const FVector& DefenderPoint)
{
	bReinforced = true;
	Dents.Reset();
	MaxCellHp = 9999.f;
	for (float& H : Hp)
	{
		if (H > 0.f)
		{
			H = MaxCellHp;
		}
	}
	const double Side = FMath::Sign(ToPanel(DefenderPoint).Z);
	MetalSide = Side != 0.0 ? float(Side) : 1.f;
	Dynamic()->SetScalarParameterValue("Reinforced", MetalSide);
	Rebuild();
	BrecheAssets::Play3D(this, "reinforce", FromPanel(FVector(WidthM * 0.5, 1.2, 0)), 0.f, 30.f);
	OnChanged.Broadcast(this);
}

UMaterialInstanceDynamic* ABrecheWall::Dynamic()
{
	if (!Mid)
	{
		Mid = UMaterialInstanceDynamic::Create(Material, this);
		for (int32 I = 0; I < Skin->GetNumSections(); ++I)
		{
			Skin->SetMaterial(I, Mid);
		}
	}
	return Mid;
}

void ABrecheWall::Tick(float Dt)
{
	Super::Tick(Dt);
	// Quadratic ease-out over 3.8 s, as Godot's tween of edge_heat.
	EdgeHeat = FMath::Max(0.f, EdgeHeat - Dt / 3.8f);
	const float Shown = EdgeHeat * EdgeHeat;
	Dynamic()->SetScalarParameterValue("EdgeHeat", Shown);
	if (EdgeHeat <= 0.f)
	{
		SetActorTickEnabled(false);
	}
}

void ABrecheWall::RemoveCells(TArray<int32> Indices, const FVector& FxPos, const FVector& FxNormal)
{
	if (!bHasPhase)
	{
		FracturePhase = FMath::FRandRange(-32.0, 32.0);
		bHasPhase = true;
	}
	for (const int32 I : Indices)
	{
		OpenCell(I);
	}
	if (Kind == EBrecheWallKind::Wall && Alive > 0)
	{
		// Pieces no longer held by the panel's border fall out.
		const TArray<int32> Disconnected = Unsupported();
		for (const int32 I : Disconnected)
		{
			OpenCell(I);
		}
		Indices.Append(Disconnected);
	}
	if (Kind == EBrecheWallKind::Barricade && IntactRatio() < 0.35f && Alive > 0)
	{
		DestroyAll();
		return;
	}
	Rebuild();
	UpdateNavLinks();
	Debris(FxPos, FxNormal, Indices.Num());
	ScatterFloorRubble(FxPos, Indices.Num());
	if (Indices.Num() > 2)
	{
		BrecheAssets::Play3D(this, Kind != EBrecheWallKind::Barricade ? FName("debris") : FName("wood_break"), FxPos, 0.f, 45.f);
	}
	else
	{
		BrecheAssets::Play3D(this, "chip", FxPos, -8.f, 25.f);
	}
	OnChanged.Broadcast(this);
}

void ABrecheWall::OpenCell(int32 I)
{
	if (Hp[I] > 0.f)
	{
		Alive -= 1;
	}
	Hp[I] = 0.f;
	Dents.Remove(I);
}

TArray<int32> ABrecheWall::Unsupported() const
{
	TArray<uint8> Visited;
	Visited.SetNumZeroed(Hp.Num());
	TArray<int32> Queue;
	for (int32 Y = 0; Y < Rows; ++Y)
	{
		for (int32 X = 0; X < Cols; ++X)
		{
			if (X != 0 && X != Cols - 1 && Y != 0 && Y != Rows - 1)
			{
				continue;
			}
			const int32 I = Y * Cols + X;
			if (Hp[I] > 0.f)
			{
				Visited[I] = 1;
				Queue.Add(I);
			}
		}
	}
	for (int32 Next = 0; Next < Queue.Num(); ++Next)
	{
		const int32 I = Queue[Next];
		for (const FIntPoint& N : SupportNeighbors)
		{
			const int32 X = I % Cols + N.X;
			const int32 Y = I / Cols + N.Y;
			if (X < 0 || Y < 0 || X >= Cols || Y >= Rows)
			{
				continue;
			}
			const int32 J = Y * Cols + X;
			if (Hp[J] > 0.f && Visited[J] == 0)
			{
				Visited[J] = 1;
				Queue.Add(J);
			}
		}
	}
	TArray<int32> Result;
	for (int32 I = 0; I < Hp.Num(); ++I)
	{
		if (Hp[I] > 0.f && Visited[I] == 0)
		{
			Result.Add(I);
		}
	}
	return Result;
}

void ABrecheWall::UpdateNavLinks()
{
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld())
	{
		return;
	}
	if (Kind == EBrecheWallKind::Floor)
	{
		if (!bFloorOpened && IntactRatio() < 0.45f)
		{
			bFloorOpened = true;
			const FVector Top = FromPanel(FVector(WidthM * 0.5, HeightM * 0.5, -0.2)) + FVector(0, 0, 5.0);
			AddLink(Top, FVector(Top.X, Top.Y, 5.0), false);  // down to the ground floor (Godot FLOOR_Y[0] = 0)
		}
		return;
	}
	for (const FVector2D& Run : WalkableHoles())
	{
		bool bKnown = false;
		for (const FVector2D& K : NavHoles)
		{
			bKnown |= Run.X < K.Y && Run.Y > K.X;
		}
		if (bKnown)
		{
			continue;
		}
		NavHoles.Add(Run);
		const double MidX = (Run.X + Run.Y) * 0.5;
		AddLink(FromPanel(FVector(MidX, 0.05, 0.75)), FromPanel(FVector(MidX, 0.05, -0.75)), true);
	}
}

void ABrecheWall::AddLink(const FVector& A, const FVector& B, bool bBothWays)
{
	const FTransform Xf((A + B) * 0.5);
	ANavLinkProxy* L = GetWorld()->SpawnActorDeferred<ANavLinkProxy>(ANavLinkProxy::StaticClass(), Xf, this);
	if (!L)
	{
		return;
	}
	FNavigationLink Link(A - Xf.GetLocation(), B - Xf.GetLocation());
	Link.Direction = bBothWays ? ENavLinkDirection::BothWays : ENavLinkDirection::LeftToRight;
	L->PointLinks.Reset();
	L->PointLinks.Add(Link);
	L->FinishSpawning(Xf);
	Links.Add(L);
	if (UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
	{
		Nav->AddDirtyArea(FBox(TArray<FVector>{A, B}).ExpandBy(100.0), ENavigationDirtyFlag::All, "BrecheWallLink");
	}
}

TArray<FVector2D> ABrecheWall::WalkableHoles() const
{
	TArray<FVector2D> Runs;
	const int32 NeedRows = FMath::Min(Rows, FMath::CeilToInt32(1.9f / CellH));
	int32 Start = -1;
	for (int32 C = 0; C <= Cols; ++C)
	{
		bool bOpen = false;
		if (C < Cols)
		{
			bOpen = true;
			for (int32 R = 0; R < NeedRows; ++R)
			{
				if (Hp[R * Cols + C] > 0.f)
				{
					bOpen = false;
					break;
				}
			}
		}
		if (bOpen && Start < 0)
		{
			Start = C;
		}
		else if (!bOpen && Start >= 0)
		{
			if ((C - Start) * CellW >= 0.75f)
			{
				Runs.Add(FVector2D(Start * CellW, C * CellW));
			}
			Start = -1;
		}
	}
	return Runs;
}

void ABrecheWall::Spark(const FVector& P, const FVector& N)
{
	BrecheAssets::Effect(this, "impact_metal", P, N.Rotation());
	BrecheAssets::Play3D(this, "ricochet", P, -6.f, 25.f);
}

void ABrecheWall::ScatterFloorRubble(const FVector& Origin, int32 MissingCells)
{
	constexpr int32 MaxPerWall = 32;
	int32 Existing = 0;
	for (const auto& Entry : FloorRubble)
	{
		Existing += Entry.Value->GetInstanceCount();
	}
	if (MissingCells < 4 || Existing >= MaxPerWall || !RubbleMesh ||
		GetNetMode() == NM_DedicatedServer || !FApp::CanEverRender())
	{
		return;
	}

	// Separate random stream: visual variation never changes gameplay randomness.
	FRandomStream Random(int32(HashCombine(GetTypeHash(GetActorLocation()), GetTypeHash(Alive))));
	const int32 Count = FMath::Min(MaxPerWall - Existing, FMath::Clamp(MissingCells / 2, 3, 12));
	const FCollisionObjectQueryParams Objects(ECC_WorldStatic);
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(BrecheRubble), false, this);
	for (int32 I = 0; I < Count; ++I)
	{
		const FVector Sample = Origin + FVector(Random.FRandRange(-68.f, 68.f),
			Random.FRandRange(-68.f, 68.f), 12.f);
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByObjectType(Hit, Sample, Sample - FVector(0, 0, 420.f), Objects, Query) ||
			Hit.ImpactNormal.Z <= 0.94f)
		{
			continue;
		}

		// Keep piles already present across reinforcement; changes only affect newly shed pieces.
		FName Finish = DebrisKind();
		if (Finish == FName("masonry") && Random.FRand() < 0.35f)
		{
			Finish = "mortar";
		}
		auto* Group = FloorRubble.FindRef(Finish).Get();
		if (!Group)
		{
			Group = NewObject<UInstancedStaticMeshComponent>(this);
			Group->SetupAttachment(Skin);
			Group->SetStaticMesh(RubbleMesh);
			Group->SetCollisionProfileName(TEXT("NoCollision"));
			Group->SetCanEverAffectNavigation(false);
			Group->SetCastShadow(false);
			Group->SetCullDistances(1400, 1700);
			if (RubbleMaterial)
			{
				auto* FinishMaterial = UMaterialInstanceDynamic::Create(RubbleMaterial, Group);
				const FLinearColor Color = Finish == FName("wood") ? FLinearColor(0.30f, 0.18f, 0.095f)
					: Finish == FName("metal") ? FLinearColor(0.21f, 0.24f, 0.28f)
					: Finish == FName("masonry") ? FLinearColor(0.36f, 0.13f, 0.075f)
					: Finish == FName("mortar") ? FLinearColor(0.30f, 0.28f, 0.26f)
					: FLinearColor(0.56f, 0.52f, 0.45f);
				FinishMaterial->SetVectorParameterValue("Color", Color);
				FinishMaterial->SetScalarParameterValue("Roughness", Finish == FName("metal") ? 0.38f : 0.86f);
				Group->SetMaterial(0, FinishMaterial);
			}
			Group->RegisterComponent();
			FloorRubble.Add(Finish, Group);
		}
		const FVector Scale(Random.FRandRange(0.045f, 0.16f), Random.FRandRange(0.04f, 0.12f),
			Random.FRandRange(0.017f, 0.045f));
		const FRotator Rotation(Random.FRandRange(-5.f, 5.f), Random.FRandRange(0.f, 360.f),
			Random.FRandRange(-8.f, 8.f));
		const FVector Position = Hit.ImpactPoint + FVector(0, 0, Scale.Z * 50.0 + 1.0);
		Group->AddInstance(FTransform(Rotation, Position, Scale), true);
	}
}

void ABrecheWall::Debris(const FVector& P, const FVector& N, int32 Count)
{
	const FName Kind_ = DebrisKind();
	BrecheAssets::Effect(this, *FString::Printf(TEXT("impact_%s"), *Kind_.ToString()), P, N.Rotation(), Count < 4 ? 1.f : 1.8f);
	if (Count >= 12)
	{
		// Breach: a thick cloud on both sides that hangs for a while.
		const float Size = FMath::Clamp(Count * 0.05f, 1.4f, 3.2f);
		BrecheAssets::Effect(this, "dust", P + N * 35.0, N.Rotation(), Size);
		BrecheAssets::Effect(this, "dust", P - N * 35.0, (-N).Rotation(), Size * 0.8f);
	}
	else if (Count > 3)
	{
		BrecheAssets::Effect(this, "dust", P, N.Rotation(), FMath::Clamp(Count * 0.05f, 0.6f, 2.5f));
	}
}
