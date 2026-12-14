#include "Map/BrechePreviewMode.h"
#include "UI/BrecheMenus.h"

#include "Camera/CameraActor.h"
#include "Components/InputComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/DefaultPawn.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "TimerManager.h"
#if WITH_EDITOR
#include "Map/BrecheWall.h"
#include "Misc/PackageName.h"
#include "ProceduralMeshComponent.h"
#include "UObject/SavePackage.h"
#endif

ABrechePreviewMode::ABrechePreviewMode()
{
	PlayerControllerClass = ABrechePreviewController::StaticClass();
	DefaultPawnClass = ADefaultPawn::StaticClass();
}

void ABrechePreviewController::BeginPlay()
{
	Super::BeginPlay();
	FBrecheMenus::LoadOptions(GetWorld());
	for (TActorIterator<ACameraActor> It(GetWorld()); It; ++It)
	{
		if (It->Tags.Num() >= 2 && It->ActorHasTag(FName(TEXT("BrechePreviewView"))))
		{
			Views.Add(*It);
		}
	}
	Views.Sort([](const ACameraActor& A, const ACameraActor& B)
	{
		return A.Tags[1].LexicalLess(B.Tags[1]);
	});
	if (FParse::Param(FCommandLine::Get(), TEXT("BrechePreviewTest")))
	{
		if (!FParse::Value(FCommandLine::Get(), TEXT("BrechePreviewOutput="), TestPath))
		{
			TestPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PreviewVerification"));
		}
		TestPath = FPaths::ConvertRelativePathToFull(TestPath);
		IFileManager::Get().MakeDirectory(*TestPath, true);
		GetWorldTimerManager().SetTimer(TestTimer, this, &ABrechePreviewController::TestStep, TestDelay, true, 2.5f);
	}
	else if (GEngine)
	{
		GEngine->AddOnScreenDebugMessage(-1, 8.f, FColor::White,
			TEXT("Riviera : WASD pour voler | F2 : vue suivante | F1 : revenir au vol | Echap : quitter"));
	}
}

void ABrechePreviewController::SetupInputComponent()
{
	Super::SetupInputComponent();
	check(InputComponent);
	InputComponent->BindKey(EKeys::F2, IE_Pressed, this, &ABrechePreviewController::NextView);
	InputComponent->BindKey(EKeys::F1, IE_Pressed, this, &ABrechePreviewController::ResumeFly);
	InputComponent->BindKey(EKeys::Escape, IE_Pressed, this, &ABrechePreviewController::ExitPreview);
}

void ABrechePreviewController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	// The engine's default flying pawn uses a grey sphere visible to external cameras.
	if (InPawn)
	{
		if (auto* Mesh = InPawn->FindComponentByClass<UStaticMeshComponent>())
		{
			Mesh->SetHiddenInGame(true, true);
		}
	}
}

void ABrechePreviewController::NextView()
{
	if (Views.IsEmpty()) return;
	CurrentView = (CurrentView + 1) % Views.Num();
	SetViewTarget(Views[CurrentView]);
}

void ABrechePreviewController::ResumeFly()
{
	if (GetPawn()) SetViewTarget(GetPawn());
}

void ABrechePreviewController::ExitPreview()
{
	if (GetWorld()->WorldType != EWorldType::PIE)
	{
		FPlatformMisc::RequestExit(false);
	}
}

void ABrechePreviewController::TestStep()
{
	if (TestIndex >= Views.Num())
	{
		int32 Captures = 0;
		for (int32 I = 0; I < Views.Num(); ++I)
		{
			const FString File = FPaths::Combine(TestPath, FString::Printf(TEXT("riviera_%02d.png"), I + 1));
			Captures += IFileManager::Get().FileSize(*File) > 1024 ? 1 : 0;
		}
		UE_LOG(LogTemp, Display, TEXT("BRECHE_PREVIEW views=%d captures=%d"), Views.Num(), Captures);
		ExitPreview();
		return;
	}
	if (!bTestCapture)
	{
		SetViewTarget(Views[TestIndex]);
		bTestCapture = true;
		return;
	}
	const FString File = FPaths::Combine(TestPath, FString::Printf(TEXT("riviera_%02d.png"), TestIndex + 1));
	FScreenshotRequest::RequestScreenshot(File, false, false);
	bTestCapture = false;
	++TestIndex;
}

bool ABrechePreviewMode::SaveRivieraPreview(UWorld* World)
{
#if WITH_EDITOR
	if (World && World->GetOutermost()->GetName() == TEXT("/Game/Breche/Maps/Previews/RivieraPreview"))
	{
				// Wall sections and collision are generated from saved parameters during BeginPlay.
		// Do not serialize the transient generated physics geometries into the preview level.
		for (TActorIterator<ABrecheWall> It(World); It; ++It)
		{
			if (auto* Mesh = It->FindComponentByClass<UProceduralMeshComponent>())
			{
				Mesh->ClearAllMeshSections();
			}
		}
		UPackage* Package = World->GetOutermost();
		const FString MapFile = FPackageName::LongPackageNameToFilename(Package->GetName(), FPackageName::GetMapPackageExtension());
		FSavePackageArgs Args;
		Args.TopLevelFlags = RF_Public | RF_Standalone;
		UE_LOG(LogTemp, Display, TEXT("BRECHE saving Riviera package %s"), *MapFile);
		return UPackage::SavePackage(Package, World, *MapFile, Args);
	}
#endif
	return false;
}
