#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Actors/BrecheBulletTarget.h"
#include "BrecheWall.generated.h"

class UProceduralMeshComponent;
class UInstancedStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;
class UMaterialInstanceDynamic;

UENUM(BlueprintType)
enum class EBrecheWallKind : uint8
{
	Wall,
	Exterior,
	Floor,
	Barricade,
};

DECLARE_MULTICAST_DELEGATE_OneParam(FBrecheWallChanged, class ABrecheWall*);

/**
 * A wall, floor hatch or barricade made of small cells (scripts/map/destructible.gd). Bullets, melee
 * and explosives remove cells; the drawn surface (FBrecheWallSkin) is also the collision, so shots,
 * sight, grenades and movement meet exactly what is on screen. The dynamic navmesh follows the holes.
 *
 * Panel frame, as in Godot and in metres: the surface spans x in [0, WidthM], y in [0, HeightM],
 * z in [-ThicknessM/2, ThicknessM/2]. In the actor's space that is (x, z, y) * 100: the panel's
 * height is Unreal Z, its front (+z) is the actor's +Y.
 *
 * As in Godot, holes are crossed through navigation links (the floor under a wall is not part of the
 * navmesh): a two-way link across each hole a person fits through, a one-way link down an opened hatch.
 */
UCLASS()
class BRECHE_API ABrecheWall : public AActor, public IBrecheBulletTarget
{
	GENERATED_BODY()

public:
	ABrecheWall();

	static constexpr float BulletSplash = 0.3f;  // share of a bullet's damage taken by the four cells around the hit

	UPROPERTY(EditAnywhere, Category = "Brèche")
	EBrecheWallKind Kind = EBrecheWallKind::Wall;

	UPROPERTY(EditAnywhere, Category = "Brèche", meta = (ClampMin = "0.1"))
	float WidthM = 4.f;

	UPROPERTY(EditAnywhere, Category = "Brèche", meta = (ClampMin = "0.1"))
	float HeightM = 3.f;

	UPROPERTY(EditAnywhere, Category = "Brèche", meta = (ClampMin = "0.02"))
	float ThicknessM = 0.2f;

	UPROPERTY(EditAnywhere, Category = "Brèche", meta = (ClampMin = "0.05"))
	float CellM = 0.25f;

	/** Doors and windows: panel-frame rectangles (metres) with no cell. */
	UPROPERTY(EditAnywhere, Category = "Brèche")
	TArray<FBox2D> Openings;

	/** Defenders can put a metal sheet on it (walls between rooms, hatches). */
	UPROPERTY(EditAnywhere, Category = "Brèche")
	bool bReinforceable = false;

	/** The wall material (M_PavWall instance: wallpaper, tiles, brick; vertex colours mark the breaks). */
	UPROPERTY(EditAnywhere, Category = "Brèche")
	TObjectPtr<UMaterialInterface> Material;

	FBrecheWallChanged OnChanged;

	virtual bool BulletHit(const FHitResult& Hit, const FVector& Dir, float Damage, float WallDamage, class ABrecheCombatant* By) override;
	virtual void MeleeHit(const FHitResult& Hit, const FVector& Dir, class ABrecheCombatant* By) override;
	/** Grenades: Power 1 breaks the wall within 1.3 m, as the frag grenade. */
	virtual void Blast(const FVector& Origin, float Power) override;

	/** Explosion or melee: removes the cells inside a fracture of half size (metres) around a world point. Hard breaches also cut reinforced surfaces. */
	int32 Cut(const FVector& WorldCenter, float HalfWM, float HalfHM, bool bHard = false);
	/** Removes cells within a sphere (grenades); cracks the ones at its edge. */
	int32 BlastRadius(const FVector& WorldCenter, float RadiusM);
	void DestroyAll();
	/** Whole again, without metal: the start of a round. */
	void Restore();
	bool CanReinforce() const;
	/** The metal sheet goes on the side of DefenderPoint; bullets and normal charges stop. */
	void Reinforce(const FVector& DefenderPoint);

	float IntactRatio() const;
	bool IsFullyOpen() const { return Alive == 0; }
	bool IsReinforced() const { return bReinforced; }
	/** Panel side (+1 front, -1 back) the metal faces: the defenders' side. */
	float GetMetalSide() const { return MetalSide; }
	int32 Columns() const { return Cols; }
	int32 RowCount() const { return Rows; }
	const TArray<float>& CellHp() const { return Hp; }
	/** Panel-frame columns (metres) where the bottom 1.9 m is fully open: where a person can walk through. */
	TArray<FVector2D> WalkableHoles() const;

	FVector ToPanel(const FVector& World) const;
	FVector FromPanel(const FVector& Panel) const;
	/** World direction of the panel's +z face. */
	FVector Front() const;
	FVector CellCenterWorld(int32 I) const { return FromPanel(CellCenter(I)); }

protected:
	virtual void OnConstruction(const FTransform& Xf) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UProceduralMeshComponent> Skin;

private:
	void Init();
	void Rebuild();
	double NoiseSeed() const;
	FVector CellCenter(int32 I) const;
	int32 CellAt(const FVector& Panel) const;
	int32 SolidNear(const FVector& Panel) const;
	void RemoveCells(TArray<int32> Indices, const FVector& FxPos, const FVector& FxNormal);
	void OpenCell(int32 I);
	TArray<int32> Unsupported() const;
	void Spark(const FVector& P, const FVector& N);
	void Debris(const FVector& P, const FVector& N, int32 Count);
	FName DebrisKind() const;
	void ScatterFloorRubble(const FVector& Origin, int32 MissingCells);
	UMaterialInstanceDynamic* Dynamic();
	/** Godot's House._on_surface_changed: a link across each new walkable hole, one down an opened hatch. */
	void UpdateNavLinks();
	void AddLink(const FVector& A, const FVector& B, bool bBothWays);

	int32 Cols = 1;
	int32 Rows = 1;
	float CellW = 0.25f;
	float CellH = 0.25f;
	TArray<float> Hp;
	float MaxCellHp = 3.f;
	int32 Alive = 0;
	bool bReinforced = false;
	float MetalSide = 0.f;
	// Precise cuts stay apart from the coarse support and damage grid.
	TArray<FBox2D> CutShapes;
	TSet<int32> CutCells;
	TMap<int32, FVector> Dents;
	bool bHasPhase = false;
	double FracturePhase = 0.0;
	float EdgeHeat = 0.f;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Mid;

	UPROPERTY()
	TObjectPtr<UStaticMesh> RubbleMesh;

	UPROPERTY(Transient)
	TMap<FName, TObjectPtr<UInstancedStaticMeshComponent>> FloorRubble;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> RubbleMaterial;

	TArray<FVector2D> NavHoles;  // panel-frame runs [x0, x1] already linked
	bool bFloorOpened = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<class ANavLinkProxy>> Links;
};
