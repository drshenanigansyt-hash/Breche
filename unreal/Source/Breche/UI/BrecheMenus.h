#pragma once

#include "CoreMinimal.h"
#include "Core/BrecheTypes.h"

class ABrecheGameMode;
class SOverlay;
class SWidget;

/**
 * The menus of scripts/main.gd, in Slate (no editor asset): home with quick match settings, options,
 * controls, credits, the operator screen before each round, pause and the end of the match.
 * Owned by the game mode; screens are rebuilt whole on each change, one frame later (never from inside
 * the click that triggers it).
 */
class BRECHE_API FBrecheMenus : public TSharedFromThis<FBrecheMenus>
{
public:
	explicit FBrecheMenus(ABrecheGameMode* InGame);
	~FBrecheMenus();

	void ShowMain();
	void ShowOptions(TFunction<void()> Back);
	void ShowControls(TFunction<void()> Back);
	void ShowCredits(TFunction<void()> Back);
	void ShowSelect();
	void ShowPause();
	void ShowMatchOver();
	void Hide();
	bool IsShown() const { return bShown; }
	/** Which screen is up ("main", "options", "select", "pause", "over"...), for the tests. */
	FName Screen() const { return Current; }

	/** Reads the stored options (sensitivity, field of view, volume, quality, 3D resolution) and applies them. */
	static void LoadOptions(UWorld* World);

	/** Quick match settings: starting side (-1 at random, else EBrecheSide) and bot difficulty. */
	int32 StartSide = -1;
	int32 Difficulty = 1;

private:
	void SetScreen(FName Name, TSharedRef<SWidget> Content);
	void Defer(TFunction<void(FBrecheMenus&)> Fn);
	TSharedRef<SWidget> Choices(const TArray<TPair<FString, int32>>& Options, int32 CurrentValue, TFunction<void(int32)> Set, int32 Size = 13);
	TSharedRef<SWidget> Slider(const FString& Title, const FString& Key, float Lo, float Hi, float Step);
	static float Option(const FString& Key, float Default);
	static void SetOption(UWorld* World, const FString& Key, float Value);
	static void ApplyOption(UWorld* World, const FString& Key, float Value);
	void ReadyRound();
	void QuitMatch();

	TWeakObjectPtr<ABrecheGameMode> Game;
	TSharedPtr<SOverlay> Root;
	bool bShown = false;
	FName Current;
	FName SelOp;
	FName SelPrimary;
	TMap<EBrecheSide, FName> LastOp;
};
