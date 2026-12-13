#pragma once

#include "CoreMinimal.h"
#include "Core/BrecheTypes.h"

/** One gun (scripts/data/catalog.gd WEAPONS). Distances in metres, angles in degrees. */
struct FWeaponData
{
	FName Id;
	FString Name;
	FString Kind;
	float Damage = 0.f;
	float Rpm = 600.f;
	int32 Mag = 30;
	int32 Reserve = 120;
	float Reload = 2.5f;
	bool bAuto = true;
	int32 Pellets = 1;
	float Spread = 1.f;
	float AdsSpread = 0.1f;
	float Recoil = 0.5f;
	float RecoilH = 0.3f;
	float Range = 30.f;
	float WallDamage = 1.f;
	float Zoom = 1.4f;
	FName Sound;
	/** Sustained-fire pattern: sideways bias, one value per 8 shots (the same every spray). */
	TArray<float> Drift;
};

struct FOperatorData
{
	FName Id;
	FName Look;
	FString Body;  // "M", "F", "" for either
	FString Name;
	EBrecheSide Side = EBrecheSide::Attack;
	int32 Armor = 2;
	int32 Speed = 2;
	FLinearColor Color;
	TArray<FName> Primaries;
	TArray<FName> Secondaries;
	FName Unique;
	int32 UniqueCount = 1;
	FName Extra;
	int32 ExtraCount = 1;
	FString Bio;
};

struct FGadgetData
{
	FName Id;
	FString Name;
	FString Hint;
};

/** Weapons, operators, gadgets and bot names. Every name is original to this game. */
namespace BrecheCatalog
{
	BRECHE_API const FWeaponData& Weapon(FName Id);
	BRECHE_API const FOperatorData& Operator(FName Id);
	BRECHE_API const FGadgetData* Gadget(FName Id);
	BRECHE_API const TArray<FName>& Roster(EBrecheSide Side);
	BRECHE_API const TArray<FString>& BotNames();
	BRECHE_API float HealthFor(int32 Armor);
	BRECHE_API float SpeedFor(int32 Speed);
}
