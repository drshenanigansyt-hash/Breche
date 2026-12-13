#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "BrecheBulletTarget.generated.h"

class ABrecheCombatant;

UINTERFACE(MinimalAPI)
class UBrecheBulletTarget : public UInterface
{
	GENERATED_BODY()
};

/** Anything a bullet or a melee blow does more to than leave a hole: doors, walls, barricades, gadgets. */
class BRECHE_API IBrecheBulletTarget
{
	GENERATED_BODY()

public:
	/** A bullet hit. Returns true when it goes through (it carries on, weaker). */
	virtual bool BulletHit(const FHitResult& Hit, const FVector& Dir, float Damage, float WallDamage, ABrecheCombatant* By) = 0;
	/** A melee blow (rifle butt, kick). */
	virtual void MeleeHit(const FHitResult& Hit, const FVector& Dir, ABrecheCombatant* By) = 0;
	/** An explosion of `Power` (0..1 at the centre) at `Origin`. */
	virtual void Blast(const FVector& Origin, float Power) {}
};
