#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "BrecheHUD.generated.h"

class ABrecheGameMode;
class UFont;

/**
 * Stand-in HUD drawn on the canvas until Codex's UMG one replaces it: crosshair (opens with the spread),
 * hit marker, health, ammo, phase and timer, score, interaction hint, round result, damage edge.
 */
UCLASS()
class BRECHE_API ABrecheHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void DrawScoreboard(const ABrecheGameMode& Game, UFont* Font);
};
