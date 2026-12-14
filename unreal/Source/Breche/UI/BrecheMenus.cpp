#include "UI/BrecheMenus.h"
#include "Core/BrecheSceneLook.h"
#include "Core/BrecheGameMode.h"
#include "Core/BrecheSettings.h"
#include "Core/BrecheMouseLook.h"
#include "Data/BrecheCatalog.h"
#include "Actors/BrecheCombatant.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "AudioDevice.h"
#include "Containers/Ticker.h"
#include "HAL/IConsoleManager.h"
#include "Engine/PostProcessVolume.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/ConfigCacheIni.h"
#include "Framework/Application/SlateApplication.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "Brushes/SlateColorBrush.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SGridPanel.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
	// Godot's ACCENT, Color(0.98, 0.6, 0.16), given in sRGB.
	const FLinearColor Accent = FLinearColor(FColor(250, 153, 41));
	const FLinearColor DimText(1.f, 1.f, 1.f, 0.6f);
	const FLinearColor PanelColor(0.012f, 0.014f, 0.02f, 0.86f);
	const FLinearColor ButtonColor(0.1f, 0.11f, 0.14f, 1.f);

	// Flat buttons: the default style's grey image would darken every colour. The tint gives the colour,
	// the brush only lightens it on hover.
	const FButtonStyle* Flat()
	{
		static const FButtonStyle Style = []()
		{
			FButtonStyle B;
			B.SetNormal(FSlateColorBrush(FLinearColor(0.85f, 0.85f, 0.85f)));
			B.SetHovered(FSlateColorBrush(FLinearColor::White));
			B.SetPressed(FSlateColorBrush(FLinearColor(0.65f, 0.65f, 0.65f)));
			B.SetNormalPadding(FMargin(0.f));
			B.SetPressedPadding(FMargin(0.f));
			return B;
		}();
		return &Style;
	}
	const TCHAR* Section = TEXT("Breche.Options");

	// Godot sizes are pixels at 1600 x 900; Slate sizes are points, scaled with the window.
	FSlateFontInfo Font(int32 GodotSize, bool bBold = false)
	{
		return FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", FMath::RoundToInt32(GodotSize * 0.92f));
	}

	TSharedRef<STextBlock> Label(const FString& Text, int32 Size = 18, const FLinearColor& Color = FLinearColor::White, bool bWrap = true, bool bBold = false)
	{
		return SNew(STextBlock)
			.Text(FText::FromString(Text))
			.Font(Font(Size, bBold))
			.ColorAndOpacity(FSlateColor(Color))
			.AutoWrapText(bWrap);
	}

	TSharedRef<SWidget> Button(const FString& Text, TFunction<void()> Fn, int32 Size = 18, bool bOn = false, float MinHeight = 0.f)
	{
		return SNew(SBox)
			.MinDesiredHeight(MinHeight)
			[
				SNew(SButton)
				.ButtonStyle(Flat())
				.ButtonColorAndOpacity(bOn ? Accent : ButtonColor)
				.ContentPadding(FMargin(16.f, 8.f))
				.HAlign(HAlign_Center)
				.VAlign(VAlign_Center)
				.OnClicked_Lambda([Fn]() { Fn(); return FReply::Handled(); })
				[
					Label(Text, Size, bOn ? FLinearColor::Black : FLinearColor::White, false, true)
				]
			];
	}

	/** A dark panel holding a column; `Out` receives the column to fill. */
	TSharedRef<SWidget> Panel(TSharedPtr<SVerticalBox>& Out, float Width, float Pad = 26.f)
	{
		return SNew(SBox)
			.WidthOverride(Width)
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(PanelColor)
				.Padding(Pad)
				[
					SAssignNew(Out, SVerticalBox)
				]
			];
	}

	void Add(const TSharedPtr<SVerticalBox>& V, TSharedRef<SWidget> W, float Gap = 5.f)
	{
		V->AddSlot().AutoHeight().Padding(0.f, Gap)[W];
	}

	FString SideName(EBrecheSide S)
	{
		return S == EBrecheSide::Attack ? TEXT("ATTAQUE") : TEXT("DÉFENSE");
	}
}

FBrecheMenus::FBrecheMenus(ABrecheGameMode* InGame)
	: Game(InGame)
{
	SAssignNew(Root, SOverlay);
}

FBrecheMenus::~FBrecheMenus()
{
	if (bShown && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Root.ToSharedRef());
	}
}

void FBrecheMenus::Defer(TFunction<void(FBrecheMenus&)> Fn)
{
	TWeakPtr<FBrecheMenus> Weak = AsShared();
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Weak, Fn](float)
	{
		if (TSharedPtr<FBrecheMenus> M = Weak.Pin())
		{
			Fn(*M);
		}
		return false;
	}));
}

void FBrecheMenus::SetScreen(FName Name, TSharedRef<SWidget> Content)
{
	ABrecheGameMode* G = Game.Get();
	UWorld* World = G ? G->GetWorld() : nullptr;
	UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
	if (!Viewport)
	{
		return;
	}
	Current = Name;
	Root->ClearChildren();
	Root->AddSlot()[Content];
	if (!bShown)
	{
		Viewport->AddViewportWidgetContent(Root.ToSharedRef(), 50);
		bShown = true;
	}
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(World, 0))
	{
		if (UGameplayStatics::IsGamePaused(World))
		{
			FInputModeGameAndUI Mode;
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			Mode.SetHideCursorDuringCapture(false);
			PC->SetInputMode(Mode);
		}
		else
		{
			FInputModeUIOnly Mode;
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			PC->SetInputMode(Mode);
		}
		PC->SetShowMouseCursor(true);
	}
}

void FBrecheMenus::Hide()
{
	ABrecheGameMode* G = Game.Get();
	UWorld* World = G ? G->GetWorld() : nullptr;
	if (bShown && World && World->GetGameViewport())
	{
		World->GetGameViewport()->RemoveViewportWidgetContent(Root.ToSharedRef());
	}
	bShown = false;
	Current = NAME_None;
	if (APlayerController* PC = World ? UGameplayStatics::GetPlayerController(World, 0) : nullptr)
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
}

TSharedRef<SWidget> FBrecheMenus::Choices(const TArray<TPair<FString, int32>>& Options, int32 CurrentValue, TFunction<void(int32)> Set, int32 Size)
{
	TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
	for (const TPair<FString, int32>& O : Options)
	{
		const int32 Value = O.Value;
		Row->AddSlot().FillWidth(1.f).Padding(0.f, 0.f, 6.f, 0.f)
		[
			Button(O.Key, [this, Set, Value]()
			{
				Defer([Set, Value](FBrecheMenus&) { Set(Value); });
			}, Size, Value == CurrentValue)
		];
	}
	return Row;
}

// ---------------------------------------------------------------- options

float FBrecheMenus::Option(const FString& Key, float Default)
{
	float V = Default;
	if (GConfig)
	{
		GConfig->GetFloat(Section, *Key, V, GGameUserSettingsIni);
	}
	return V;
}

void FBrecheMenus::SetOption(UWorld* World, const FString& Key, float Value)
{
	if (GConfig)
	{
		GConfig->SetFloat(Section, *Key, Value, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	ApplyOption(World, Key, Value);
}

namespace
{
	constexpr int32 DefaultGraphicsQuality = 2;
	float ProfileResolution(int32 Quality)
	{
		static constexpr float Resolution[] = {70.f, 85.f, 100.f, 100.f};
		return Resolution[FMath::Clamp(Quality, 0, 3)];
	}

	void ApplyPavillonLightingBudget(UWorld* World, bool bUltra)
	{
		if (!World || !World->GetMapName().EndsWith(TEXT("Pavillon")))
		{
			return;
		}
		const float Budget = bUltra ? 2.f : 1.f;
		for (TActorIterator<APostProcessVolume> It(World); It; ++It)
		{
			if (!It->bUnbound)
			{
				continue;
			}
			FPostProcessSettings& Settings = It->Settings;
			if (Settings.bOverride_LumenSceneLightingQuality) Settings.LumenSceneLightingQuality = Budget;
			if (Settings.bOverride_LumenSceneDetail) Settings.LumenSceneDetail = Budget;
			if (Settings.bOverride_LumenFinalGatherQuality) Settings.LumenFinalGatherQuality = Budget;
			if (Settings.bOverride_LumenReflectionQuality) Settings.LumenReflectionQuality = Budget;
		}
	}
}

void FBrecheMenus::ApplyOption(UWorld* World, const FString& Key, float Value)
{
	UBrecheSettings* S = GetMutableDefault<UBrecheSettings>();
	if (Key == TEXT("sensitivity"))
	{
		S->MouseSensitivity = BrecheMouseLook::ClampSensitivity(Value);
	}
	else if (Key == TEXT("fov"))
	{
		S->VerticalFov = Value;
	}
	else if (Key == TEXT("volume"))
	{
		if (World)
		{
			if (FAudioDeviceHandle Device = World->GetAudioDevice())
			{
				Device->SetTransientPrimaryVolume(Value);
			}
		}
	}
	else if (Key == TEXT("render_percent"))
	{
		if (IConsoleVariable* Cv = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage")))
		{
			Cv->Set(FMath::Clamp(Value, 60.f, 100.f), ECVF_SetByGameOverride);
			UE_LOG(LogTemp, Display, TEXT("BRECHE_VISUAL screen_percentage=%.1f"), Cv->GetFloat());
		}
	}
	else if (Key == TEXT("quality"))
	{
		const int32 Quality = FMath::Clamp(FMath::RoundToInt32(Value), 0, 3);
		if (UGameUserSettings* U = GEngine ? GEngine->GetGameUserSettings() : nullptr)
		{
			U->SetOverallScalabilityLevel(Quality);
			U->ApplyNonResolutionSettings();
		}
		if (IConsoleVariable* HardwareLumen = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.HardwareRayTracing")))
		{
			HardwareLumen->Set(Quality == 3 ? 1 : 0, ECVF_SetByGameOverride);
		}
		ApplyPavillonLightingBudget(World, Quality == 3);
		BrecheSceneLook::Apply(World, Quality);
		ApplyOption(World, TEXT("render_percent"), Option(TEXT("render_percent"), ProfileResolution(Quality)));
	}
}

void FBrecheMenus::LoadOptions(UWorld* World)
{
	const UBrecheSettings* S = UBrecheSettings::Get();
	ApplyOption(World, TEXT("sensitivity"), Option(TEXT("sensitivity"), S->MouseSensitivity));
	ApplyOption(World, TEXT("fov"), Option(TEXT("fov"), S->VerticalFov));
	ApplyOption(World, TEXT("volume"), Option(TEXT("volume"), 1.f));
	ApplyOption(World, TEXT("quality"), Option(TEXT("quality"), DefaultGraphicsQuality));
}

TSharedRef<SWidget> FBrecheMenus::Slider(const FString& Title, const FString& Key, float Lo, float Hi, float Step)
{
	const UBrecheSettings* S = UBrecheSettings::Get();
	const float Default = Key == TEXT("sensitivity") ? S->MouseSensitivity : Key == TEXT("fov") ? S->VerticalFov : Key == TEXT("render_percent")
		? ProfileResolution(FMath::RoundToInt32(Option(TEXT("quality"), DefaultGraphicsQuality))) : 1.f;
	const float Value = FMath::Clamp(Option(Key, Default), Lo, Hi);
	auto Fmt = [](float X) { return X >= 10.f ? FString::FromInt(FMath::RoundToInt32(X)) : FString::Printf(TEXT("%.2f"), X); };
	TSharedRef<STextBlock> Lab = Label(FString::Printf(TEXT("%s : %s"), *Title, *Fmt(Value)), 16);
	TWeakObjectPtr<ABrecheGameMode> G = Game;
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[Lab]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 2.f)
		[
			SNew(SSlider)
			.MinValue(Lo)
			.MaxValue(Hi)
			.StepSize(Step)
			.MouseUsesStep(true)
			.Value(Value)
			.SliderBarColor(FLinearColor(1, 1, 1, 0.3f))
			.SliderHandleColor(Accent)
			.OnValueChanged_Lambda([Lab, Title, Key, Fmt, G](float X)
			{
				Lab->SetText(FText::FromString(FString::Printf(TEXT("%s : %s"), *Title, *Fmt(X))));
				SetOption(G.IsValid() ? G->GetWorld() : nullptr, Key, X);
			})
		];
}

// ---------------------------------------------------------------- screens

void FBrecheMenus::ShowMain()
{
	TSharedPtr<SVerticalBox> V, Card;
	TSharedRef<SWidget> Left = Panel(V, 520.f);
	Add(V, Label(TEXT("BRÈCHE"), 84, Accent, false, true), 0.f);
	Add(V, Label(TEXT("Assaut tactique en 5 contre 5 · solo contre des bots"), 17, FLinearColor(1, 1, 1, 0.75f)));
	Add(V, SNew(SSpacer).Size(FVector2D(1, 8)));
	Add(V, Label(TEXT("PARTIE RAPIDE"), 15, FLinearColor(1, 1, 1, 0.55f)));
	Add(V, Label(TEXT("Camp de départ"), 16));
	Add(V, Choices({{TEXT("Attaque"), 0}, {TEXT("Défense"), 1}, {TEXT("Au hasard"), -1}}, StartSide, [this](int32 X) { StartSide = X; ShowMain(); }));
	Add(V, Label(TEXT("Difficulté des bots"), 16));
	Add(V, Choices({{TEXT("Recrue"), 0}, {TEXT("Normal"), 1}, {TEXT("Vétéran"), 2}}, Difficulty, [this](int32 X) { Difficulty = X; ShowMain(); }));
	Add(V, Label(TEXT("Première équipe à 4 manches. Changement de camp après la 3e."), 14, DimText));
	Add(V, Button(TEXT("LANCER LA PARTIE"), [this]()
	{
		Defer([](FBrecheMenus& M)
		{
			if (ABrecheGameMode* G = M.Game.Get())
			{
				const EBrecheSide Side = M.StartSide >= 0 ? static_cast<EBrecheSide>(M.StartSide) : (FMath::RandBool() ? EBrecheSide::Attack : EBrecheSide::Defense);
				G->MenuStartMatch(Side, M.Difficulty);
			}
		});
	}, 24, true, 68.f), 10.f);
	Add(V, Button(TEXT("Options"), [this]() { Defer([](FBrecheMenus& M) { M.ShowOptions([&M]() { M.ShowMain(); }); }); }));
	Add(V, Button(TEXT("Commandes"), [this]() { Defer([](FBrecheMenus& M) { M.ShowControls([&M]() { M.ShowMain(); }); }); }));
	Add(V, Button(TEXT("Crédits"), [this]() { Defer([](FBrecheMenus& M) { M.ShowCredits([&M]() { M.ShowMain(); }); }); }));
	Add(V, Button(TEXT("Quitter"), [this]()
	{
		if (ABrecheGameMode* G = Game.Get())
		{
			UKismetSystemLibrary::QuitGame(G, UGameplayStatics::GetPlayerController(G, 0), EQuitPreference::Quit, false);
		}
	}));
	// The map card. Only the Pavillon is ported so far; the other four maps come later.
	TSharedRef<SWidget> Right = Panel(Card, 896.f);
	Add(Card, Label(TEXT("01    /    LE PAVILLON"), 34, Accent, false, true), 0.f);
	Add(Card, Label(TEXT("Maison de banlieue sur deux niveaux, jardin et rue. Murs fragiles, trappes et fenêtres : la carte d'origine de Brèche."), 18));
	Add(Card, Label(TEXT("Riviera, Dépôt, Méridien et Canopée arrivent avec la suite du portage."), 14, DimText));

	SetScreen("main", SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(70.f, 38.f, 0.f, 0.f)[Left]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0.f, 0.f, 70.f, 38.f)[Right]);
}

void FBrecheMenus::ShowOptions(TFunction<void()> Back)
{
	TSharedPtr<SVerticalBox> V;
	TSharedRef<SWidget> P = Panel(V, 560.f);
	Add(V, Label(TEXT("OPTIONS"), 40, Accent, false, true), 0.f);
	Add(V, Slider(TEXT("Sensibilité de la souris"), TEXT("sensitivity"), BrecheMouseLook::MinSensitivity, BrecheMouseLook::MaxSensitivity, 0.01f));
	Add(V, Slider(TEXT("Champ de vision"), TEXT("fov"), 70.f, 110.f, 1.f));
	Add(V, Slider(TEXT("Volume"), TEXT("volume"), 0.f, 1.f, 0.05f));
	Add(V, Slider(TEXT("Résolution 3D (%)"), TEXT("render_percent"), 60.f, 100.f, 5.f));
	Add(V, Label(TEXT("Qualité graphique"), 16));
	const int32 Q = FMath::RoundToInt32(Option(TEXT("quality"), DefaultGraphicsQuality));
	Add(V, Choices({{TEXT("Basse"), 0}, {TEXT("Moyenne"), 1}, {TEXT("Haute"), 2}, {TEXT("Ultra"), 3}}, Q, [this, Back](int32 X)
	{
		SetOption(Game.IsValid() ? Game->GetWorld() : nullptr, TEXT("quality"), float(X));
		ShowOptions(Back);
	}));
	Add(V, Button(TEXT("Retour"), [this, Back]() { Defer([Back](FBrecheMenus&) { Back(); }); }), 12.f);
	SetScreen("options", SNew(SOverlay) + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(70.f, 80.f, 0.f, 0.f)[P]);
}

void FBrecheMenus::ShowControls(TFunction<void()> Back)
{
	const bool bAzerty = UBrecheSettings::Get()->bAzerty;
	const TArray<TPair<FString, FString>> Rows = {
		{bAzerty ? TEXT("Z Q S D") : TEXT("W A S D"), TEXT("Se déplacer")},
		{TEXT("Maj"), TEXT("Sprint")},
		{TEXT("C / Ctrl"), TEXT("S'accroupir")},
		{bAzerty ? TEXT("A / E") : TEXT("Q / E"), TEXT("Se pencher à gauche / à droite")},
		{TEXT("R"), TEXT("Recharger")},
		{TEXT("F"), TEXT("Ouvrir / fermer une porte ; maintenir : renforcer un mur")},
		{TEXT("V"), TEXT("Coup de crosse")},
		{TEXT("1 / 2"), TEXT("Arme principale / secondaire")},
		{TEXT("Tab"), TEXT("Tableau des scores")},
		{TEXT("N"), TEXT("Passer la préparation")},
		{TEXT("Échap / P"), TEXT("Pause")},
		{TEXT("Clic gauche"), TEXT("Tirer / coéquipier suivant en spectateur")},
		{TEXT("Clic droit"), TEXT("Viser / coéquipier précédent en spectateur")},
	};
	TSharedPtr<SVerticalBox> V;
	TSharedRef<SWidget> P = Panel(V, 760.f);
	Add(V, Label(TEXT("COMMANDES"), 40, Accent, false, true), 0.f);
	TSharedRef<SGridPanel> Grid = SNew(SGridPanel);
	for (int32 I = 0; I < Rows.Num(); ++I)
	{
		Grid->AddSlot(0, I).Padding(0.f, 3.f, 24.f, 3.f)[Label(Rows[I].Key, 16, Accent, false, true)];
		Grid->AddSlot(1, I).Padding(0.f, 3.f)[Label(Rows[I].Value, 16, FLinearColor::White, false)];
	}
	Add(V, Grid);
	Add(V, Label(TEXT("Les touches suivent la position du clavier : sur AZERTY, avancer est sur Z. Gadgets, drones et caméras arrivent avec la suite du portage."), 14, DimText));
	Add(V, Button(TEXT("Retour"), [this, Back]() { Defer([Back](FBrecheMenus&) { Back(); }); }), 10.f);
	SetScreen("controls", SNew(SOverlay) + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(70.f, 60.f, 0.f, 0.f)[P]);
}

void FBrecheMenus::ShowCredits(TFunction<void()> Back)
{
	TSharedPtr<SVerticalBox> V;
	TSharedRef<SWidget> P = Panel(V, 700.f);
	Add(V, Label(TEXT("CRÉDITS"), 40, Accent, false, true), 0.f);
	Add(V, Label(TEXT("Brèche : jeu original, fait avec Godot 4, porté sous Unreal Engine 5."), 17));
	Add(V, Label(TEXT("Modèles 3D, textures et ciel : Poly Haven (CC0)."), 17));
	Add(V, Label(TEXT("Opérateurs, animations, armes, bras, gadgets, effets et décor : modélisés dans Blender par les scripts du projet (tools/blender/)."), 17));
	Add(V, Label(TEXT("Sons : générés par le projet (tools/gen_sounds.py)."), 17));
	Add(V, Button(TEXT("Retour"), [this, Back]() { Defer([Back](FBrecheMenus&) { Back(); }); }), 12.f);
	SetScreen("credits", SNew(SOverlay) + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(70.f, 80.f, 0.f, 0.f)[P]);
}

void FBrecheMenus::ShowSelect()
{
	ABrecheGameMode* G = Game.Get();
	if (!G)
	{
		return;
	}
	const EBrecheSide Side = G->NextRoundSide();
	const TArray<FName>& Roster = BrecheCatalog::Roster(Side);
	if (SelOp.IsNone() || !Roster.Contains(SelOp))
	{
		SelOp = LastOp.Contains(Side) ? LastOp[Side] : Roster[0];
		SelPrimary = NAME_None;
	}
	const FOperatorData& Op = BrecheCatalog::Operator(SelOp);
	if (!Op.Primaries.Contains(SelPrimary))
	{
		SelPrimary = Op.Primaries[0];
	}

	// Header.
	TSharedPtr<SVerticalBox> Top;
	TSharedRef<SWidget> Head = Panel(Top, 1520.f, 18.f);
	Add(Top, SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[Label(FString::Printf(TEXT("MANCHE %d  ·  VOUS ÊTES EN %s"), G->Round + 1, *SideName(Side)), 26, Accent, false, true)]
		+ SHorizontalBox::Slot().AutoWidth().Padding(40.f, 4.f, 0.f, 0.f)[Label(FString::Printf(TEXT("Score : %d - %d"), G->TeamScore[0], G->TeamScore[1]), 22, FLinearColor::White, false)], 0.f);

	// Operators.
	TSharedPtr<SVerticalBox> Left;
	TSharedRef<SWidget> LeftP = Panel(Left, 330.f, 18.f);
	Add(Left, Label(TEXT("OPÉRATEURS"), 15, FLinearColor(1, 1, 1, 0.55f)), 0.f);
	for (FName Id : Roster)
	{
		const FOperatorData& O = BrecheCatalog::Operator(Id);
		const FGadgetData* Gd = BrecheCatalog::Gadget(O.Unique);
		const bool bOn = Id == SelOp;
		Add(Left, SNew(SBox).MinDesiredHeight(74.f)
		[
			SNew(SButton)
				.ButtonStyle(Flat())
			.ButtonColorAndOpacity(bOn ? Accent : ButtonColor)
			.ContentPadding(FMargin(14.f, 8.f))
			.VAlign(VAlign_Center)
			.OnClicked_Lambda([this, Id]()
			{
				Defer([Id](FBrecheMenus& M) { M.SelOp = Id; M.SelPrimary = NAME_None; M.ShowSelect(); });
				return FReply::Handled();
			})
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Label(O.Name, 19, bOn ? FLinearColor::Black : FLinearColor::White, false, true)]
				+ SVerticalBox::Slot().AutoHeight()[Label(Gd ? Gd->Name : FString(), 14, bOn ? FLinearColor(0, 0, 0, 0.75f) : DimText, false)]
			]
		]);
	}

	// Details.
	TSharedPtr<SVerticalBox> Mid;
	TSharedRef<SWidget> MidP = Panel(Mid, 720.f, 22.f);
	Add(Mid, Label(Op.Name, 44, Op.Color, false, true), 0.f);
	Add(Mid, Label(Op.Bio, 17, FLinearColor(1, 1, 1, 0.85f)));
	Add(Mid, Label(FString::Printf(TEXT("Armure  %d/3      Vitesse  %d/3      Points de vie  %d"), Op.Armor, Op.Speed, FMath::RoundToInt32(BrecheCatalog::HealthFor(Op.Armor))), 17));
	Add(Mid, Label(TEXT("GADGETS"), 15, FLinearColor(1, 1, 1, 0.55f)), 8.f);
	for (const TPair<FName, int32>& Pair : TArray<TPair<FName, int32>>{{Op.Unique, Op.UniqueCount}, {Op.Extra, Op.ExtraCount}})
	{
		if (const FGadgetData* Gd = BrecheCatalog::Gadget(Pair.Key))
		{
			Add(Mid, Label(FString::Printf(TEXT("%s ×%d : %s"), *Gd->Name, Pair.Value, *Gd->Hint), 16));
		}
	}
	Add(Mid, Label(Side == EBrecheSide::Attack
		? TEXT("Drone ×2 : explorez et marquez les ennemis (pas encore porté).")
		: TEXT("Renforts muraux (maintenir F face à un mur) ; caméras et barricades pas encore portées."), 16));
	Add(Mid, Label(TEXT("ARME PRINCIPALE"), 15, FLinearColor(1, 1, 1, 0.55f)), 8.f);
	TArray<TPair<FString, int32>> Guns;
	for (int32 I = 0; I < Op.Primaries.Num(); ++I)
	{
		Guns.Add({BrecheCatalog::Weapon(Op.Primaries[I]).Name, I});
	}
	Add(Mid, Choices(Guns, Op.Primaries.IndexOfByKey(SelPrimary), [this](int32 I)
	{
		SelPrimary = BrecheCatalog::Operator(SelOp).Primaries[I];
		ShowSelect();
	}, 16));
	const FWeaponData& W = BrecheCatalog::Weapon(SelPrimary);
	Add(Mid, Label(FString::Printf(TEXT("Dégâts %d  ·  Cadence %d coups/min  ·  Chargeur %d  ·  %s"),
		FMath::RoundToInt32(W.Damage * FMath::Max(W.Pellets, 1)), FMath::RoundToInt32(W.Rpm), W.Mag, W.bAuto ? TEXT("automatique") : TEXT("coup par coup")), 15, FLinearColor(1, 1, 1, 0.75f)));
	if (Op.Secondaries.Num())
	{
		Add(Mid, Label(TEXT("Arme secondaire : ") + BrecheCatalog::Weapon(Op.Secondaries[0]).Name, 15, FLinearColor(1, 1, 1, 0.75f)));
	}

	// Objective and ready.
	TSharedPtr<SVerticalBox> Right;
	TSharedRef<SWidget> RightP = Panel(Right, 410.f, 22.f);
	Add(Right, Label(TEXT("LE PAVILLON"), 21, Accent, false, true), 0.f);
	if (Side == EBrecheSide::Attack)
	{
		Add(Right, Label(TEXT("Entrez dans la maison et éliminez les défenseurs avant la fin du temps."), 16));
		Add(Right, Label(TEXT("Murs fragiles : tirez au travers, ouvrez une brèche, passez par les fenêtres."), 16));
	}
	else
	{
		Add(Right, Label(TEXT("Tenez la maison jusqu'à la fin du temps ou éliminez les attaquants."), 16));
		Add(Right, Label(TEXT("Pendant les 45 s de préparation, renforcez les murs (maintenir F face au mur)."), 16));
	}
	Add(Right, Label(TEXT("Sites de bombe, désamorceur et choix de l'apparition arrivent avec la suite du portage."), 14, DimText));
	Add(Right, Button(TEXT("PRÊT"), [this]() { Defer([](FBrecheMenus& M) { M.ReadyRound(); }); }, 26, true, 64.f), 14.f);
	Add(Right, Button(TEXT("Abandonner la partie"), [this]() { Defer([](FBrecheMenus& M) { M.QuitMatch(); }); }));

	SetScreen("select", SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0.f, 24.f, 0.f, 0.f)[Head]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0.f, 120.f, 0.f, 0.f)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[LeftP]
			+ SHorizontalBox::Slot().AutoWidth().Padding(30.f, 0.f)[MidP]
			+ SHorizontalBox::Slot().AutoWidth()[RightP]
		]);
}

void FBrecheMenus::ReadyRound()
{
	ABrecheGameMode* G = Game.Get();
	if (!G)
	{
		return;
	}
	LastOp.Add(G->NextRoundSide(), SelOp);
	G->ChooseOperator(SelOp, SelPrimary);
	Hide();
	G->BeginRound();
}

void FBrecheMenus::QuitMatch()
{
	if (ABrecheGameMode* G = Game.Get())
	{
		G->QuitToMenu();
	}
}

void FBrecheMenus::ShowPause()
{
	TSharedPtr<SVerticalBox> V;
	TSharedRef<SWidget> P = Panel(V, 400.f);
	Add(V, Label(TEXT("PAUSE"), 40, Accent, false, true), 0.f);
	Add(V, Button(TEXT("Reprendre"), [this]() { Defer([](FBrecheMenus& M) { if (M.Game.IsValid()) M.Game->Resume(); }); }));
	Add(V, Button(TEXT("Options"), [this]() { Defer([](FBrecheMenus& M) { M.ShowOptions([&M]() { M.ShowPause(); }); }); }));
	Add(V, Button(TEXT("Commandes"), [this]() { Defer([](FBrecheMenus& M) { M.ShowControls([&M]() { M.ShowPause(); }); }); }));
	Add(V, Button(TEXT("Abandonner la partie"), [this]() { Defer([](FBrecheMenus& M) { M.QuitMatch(); }); }));
	SetScreen("pause", SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(0, 0, 0, 0.45f))]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[P]);
}

void FBrecheMenus::ShowMatchOver()
{
	ABrecheGameMode* G = Game.Get();
	if (!G)
	{
		return;
	}
	const bool bWon = G->TeamScore[0] > G->TeamScore[1];
	const FLinearColor Blue(FColor(115, 184, 255)), Red(FColor(255, 92, 77));
	TSharedPtr<SVerticalBox> V;
	TSharedRef<SWidget> P = Panel(V, 800.f, 30.f);
	Add(V, Label(bWon ? TEXT("VICTOIRE") : TEXT("DÉFAITE"), 64, bWon ? Blue : Red, false, true), 0.f);
	Add(V, Label(FString::Printf(TEXT("Score final : %d - %d"), G->TeamScore[0], G->TeamScore[1]), 24));
	TSharedRef<SGridPanel> Grid = SNew(SGridPanel);
	const TCHAR* Heads[] = {TEXT("Joueur"), TEXT("Opérateur"), TEXT("Élim."), TEXT("Morts"), TEXT("Score")};
	for (int32 C = 0; C < 5; ++C)
	{
		Grid->AddSlot(C, 0).Padding(0.f, 4.f, 30.f, 4.f)[Label(Heads[C], 15, FLinearColor(1, 1, 1, 0.55f), false)];
	}
	TArray<FString> Names;
	G->Stats.GetKeys(Names);
	Names.Sort([G](const FString& A, const FString& B)
	{
		const FBrecheStat& SA = G->Stats[A];
		const FBrecheStat& SB = G->Stats[B];
		return SA.Team != SB.Team ? SA.Team < SB.Team : SA.Score > SB.Score;
	});
	for (int32 R = 0; R < Names.Num(); ++R)
	{
		const FBrecheStat& St = G->Stats[Names[R]];
		const FLinearColor Col = St.Team == 0 ? Blue : FLinearColor(FColor(255, 115, 102));
		const FString Cells[] = {Names[R], St.Op, FString::FromInt(St.Kills), FString::FromInt(St.Deaths), FString::FromInt(St.Score)};
		for (int32 C = 0; C < 5; ++C)
		{
			Grid->AddSlot(C, R + 1).Padding(0.f, 2.f, 30.f, 2.f)[Label(Cells[C], 16, Col, false)];
		}
	}
	Add(V, Grid, 10.f);
	Add(V, Button(TEXT("Rejouer"), [this]()
	{
		Defer([](FBrecheMenus& M)
		{
			if (ABrecheGameMode* GM = M.Game.Get())
			{
				const EBrecheSide Side = M.StartSide >= 0 ? static_cast<EBrecheSide>(M.StartSide) : (FMath::RandBool() ? EBrecheSide::Attack : EBrecheSide::Defense);
				GM->QuitToMenu();
				GM->MenuStartMatch(Side, M.Difficulty);
			}
		});
	}), 12.f);
	Add(V, Button(TEXT("Menu principal"), [this]() { Defer([](FBrecheMenus& M) { M.QuitMatch(); }); }));
	SetScreen("over", SNew(SOverlay) + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0.f, 90.f, 0.f, 0.f)[P]);
}
