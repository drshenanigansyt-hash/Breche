#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "BrechePreviewMode.generated.h"

class ACameraActor;

/** Unarmed flythrough for reviewing a map's art before its match rules are ready. */
UCLASS()
class ABrechePreviewController : public APlayerController
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;
	virtual void OnPossess(APawn* InPawn) override;

private:
	void NextView();
	void ResumeFly();
	void ExitPreview();
	void TestStep();

	UPROPERTY(Transient)
	TArray<TObjectPtr<ACameraActor>> Views;
	int32 CurrentView = INDEX_NONE;
	int32 TestIndex = 0;
	bool bTestCapture = false;
	float TestDelay = 1.5f;
	FString TestPath;
	FTimerHandle TestTimer;
};

UCLASS()
class ABrechePreviewMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	ABrechePreviewMode();

	/** Noninteractive save of the single generated Riviera preview package. */
	UFUNCTION(BlueprintCallable, Category = "Breche Preview")
	static bool SaveRivieraPreview(UWorld* World);
};
