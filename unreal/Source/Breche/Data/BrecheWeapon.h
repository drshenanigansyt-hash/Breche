#pragma once

#include "CoreMinimal.h"
#include "Data/BrecheCatalog.h"

/** Ammunition and timing of one gun carried by an operator (scripts/actors/weapon.gd). */
struct BRECHE_API FBrecheWeapon
{
	FName Id;
	const FWeaponData* Data = nullptr;
	int32 Ammo = 0;
	int32 Reserve = 0;
	float Cooldown = 0.f;
	float ReloadLeft = 0.f;
	float Bloom = 0.f;  // extra spread from sustained fire, degrees
	int32 ShotIndex = 0;  // shots in the current burst (recoil pattern), back to 0 after a pause
	float SinceShot = 10.f;

	FBrecheWeapon() = default;
	explicit FBrecheWeapon(FName InId);

	void Tick(float Dt);
	/** Kick of the next shot in degrees: X sideways (+ right), Y up. Follows the drift pattern. */
	FVector2D NextRecoil();
	bool CanFire() const { return Ammo > 0 && Cooldown <= 0.f && ReloadLeft <= 0.f; }
	bool CanReload() const { return ReloadLeft <= 0.f && Ammo < Data->Mag && Reserve > 0; }
	bool StartReload();
	void CancelReload() { ReloadLeft = 0.f; }
	bool Reloading() const { return ReloadLeft > 0.f; }
};
