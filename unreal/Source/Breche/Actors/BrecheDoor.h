#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Actors/BrecheBulletTarget.h"
#include "BrecheDoor.generated.h"

class UStaticMeshComponent;
class UBoxComponent;
class USceneComponent;

/**
 * A hinged door (scripts/map/door.gd). Origin on the hinge at the floor, the leaf along +X (Unreal
 * forward) closed. door.glb is 0.9 x 2.0 m; the leaf and panels stretch to Width x Height, the
 * handles keep their size. Bots walking up open it, bullets go through, kicks and blasts break it.
 */
UCLASS()
class BRECHE_API ABrecheDoor : public AActor, public IBrecheBulletTarget
{
	GENERATED_BODY()

public:
	ABrecheDoor();

	static constexpr float OpenAngle = 90.f;
	static constexpr float SwingTime = 0.45f;

	/** Doorway size in cm, set in the level. */
	UPROPERTY(EditAnywhere, Category = "Brèche")
	float Width = 86.f;

	UPROPERTY(EditAnywhere, Category = "Brèche")
	float Height = 216.f;

	/** +1 opens toward +Y (left of the hinge looking along the leaf), -1 the other way. */
	UPROPERTY(EditAnywhere, Category = "Brèche")
	float Swing = 1.f;

	UPROPERTY(EditAnywhere, Category = "Brèche")
	bool bStartOpen = false;

	float Health = 100.f;

	bool IsOpen() const { return bOpen; }
	bool IsBroken() const { return bBroken; }
	void RestoreForRound();
	void SetOpen(bool bInOpen, bool bInstantly = false);
	void Toggle() { SetOpen(!bOpen); }
	FVector Center() const;

	virtual bool BulletHit(const FHitResult& Hit, const FVector& Dir, float Damage, float WallDamage, class ABrecheCombatant* By) override;
	virtual void MeleeHit(const FHitResult& Hit, const FVector& Dir, class ABrecheCombatant* By) override;
	virtual void Blast(const FVector& Origin, float Power) override;
	void BreakApart();

protected:
	virtual void OnConstruction(const FTransform& Xf) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> Hinge;

	/** The swinging part: leaf collision and every piece of the model. */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> Leaf;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> LeafMesh;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UBoxComponent> SlabCollision;

private:
	void FitLeaf();
	void SetAngle(float A);
	bool bOpen = false;
	bool bBroken = false;
	float Angle = 0.f;
	float AngleTarget = 0.f;
	float Check = 0.f;
};
