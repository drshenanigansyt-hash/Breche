#include "Data/BrecheWeapon.h"

FBrecheWeapon::FBrecheWeapon(FName InId)
	: Id(InId)
	, Data(&BrecheCatalog::Weapon(InId))
{
	Ammo = Data->Mag;
	Reserve = Data->Reserve;
}

void FBrecheWeapon::Tick(float Dt)
{
	Cooldown = FMath::Max(Cooldown - Dt, 0.f);
	SinceShot += Dt;
	if (SinceShot > 0.32f)
	{
		ShotIndex = 0;
	}
	Bloom = FMath::Max(Bloom - Dt * 6.f, 0.f);
	if (ReloadLeft > 0.f)
	{
		ReloadLeft -= Dt;
		if (ReloadLeft <= 0.f)
		{
			const int32 Take = FMath::Min(Data->Mag - Ammo, Reserve);
			Ammo += Take;
			Reserve -= Take;
		}
	}
}

FVector2D FBrecheWeapon::NextRecoil()
{
	const int32 I = ShotIndex++;
	SinceShot = 0.f;
	const float Climb = I < 3 ? 1.15f : (I < 10 ? 1.f : 0.85f);
	const TArray<float>& Drift = Data->Drift;
	const float Bias = Drift.Num() ? Drift[FMath::Min(I / 8, Drift.Num() - 1)] : 0.f;
	const float H = Data->RecoilH * (Bias + FMath::FRandRange(-0.35f, 0.35f));
	return FVector2D(H, Data->Recoil * Climb * FMath::FRandRange(0.92f, 1.08f));
}

bool FBrecheWeapon::StartReload()
{
	if (!CanReload())
	{
		return false;
	}
	ReloadLeft = Data->Reload;
	return true;
}
