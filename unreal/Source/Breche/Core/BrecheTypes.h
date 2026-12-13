#pragma once

#include "CoreMinimal.h"
#include "BrecheTypes.generated.h"

// Unreal works in centimetres; the Godot version (and the catalog) in metres.
constexpr float BRECHE_M = 100.f;

// Channels declared in Config/DefaultEngine.ini.
#define ECC_Bullet    ECC_GameTraceChannel1
#define ECC_Hitbox    ECC_GameTraceChannel2
#define ECC_Barricade ECC_GameTraceChannel3
#define ECC_Prop      ECC_GameTraceChannel4
#define ECC_Gadget    ECC_GameTraceChannel5
#define ECC_Sight     ECC_GameTraceChannel6

UENUM(BlueprintType)
enum class EBrecheSide : uint8
{
	Attack,
	Defense,
};

inline EBrecheSide OtherSide(EBrecheSide S) { return S == EBrecheSide::Attack ? EBrecheSide::Defense : EBrecheSide::Attack; }

UENUM(BlueprintType)
enum class EBrechePhase : uint8
{
	Select,
	Prep,
	Action,
	Planted,
	RoundEnd,
	MatchEnd,
};

UENUM(BlueprintType)
enum class EHitZone : uint8
{
	Head,
	Torso,
	Arm,
	Leg,
};
