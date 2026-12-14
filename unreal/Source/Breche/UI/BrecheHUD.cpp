#include "UI/BrecheHUD.h"
#include "Actors/BrechePlayer.h"
#include "Core/BrecheGameMode.h"
#include "Data/BrecheCatalog.h"
#include "UI/BrecheMenus.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	FString PhaseName(EBrechePhase P)
	{
		switch (P)
		{
		case EBrechePhase::Prep: return TEXT("Préparation");
		case EBrechePhase::Action: return TEXT("Action");
		case EBrechePhase::Planted: return TEXT("Désamorceur posé");
		case EBrechePhase::RoundEnd: return TEXT("Fin de manche");
		case EBrechePhase::MatchEnd: return TEXT("Fin du match");
		default: return TEXT("");
		}
	}
}

void ABrecheHUD::DrawHUD()
{
	Super::DrawHUD();
	ABrecheGameMode* G = Cast<ABrecheGameMode>(UGameplayStatics::GetGameMode(this));
	// The menus cover everything; between rounds (no player yet) there is nothing to show.
	if (!G || !Canvas || (G->Menus && (G->Menus->IsShown() || !G->Player)))
	{
		return;
	}
	UFont* Font = GEngine->GetMediumFont();
	const float W = Canvas->SizeX, H = Canvas->SizeY;
	const FVector2D C(W * 0.5f, H * 0.5f);
	const FLinearColor White(1, 1, 1, 0.9f);

	// Top: score, phase, time left.
	const int32 Left = FMath::Max(0, FMath::CeilToInt(G->PhaseLeft));
	const FString Top = FString::Printf(TEXT("%s   VOUS %d  -  %d EUX      %s  %d:%02d"), G->Player && G->Player->Side == EBrecheSide::Defense ? TEXT("DÉF") : TEXT("ATT"), G->TeamScore[0], G->TeamScore[1], *PhaseName(G->Phase), Left / 60, Left % 60);
	float TW, TH;
	GetTextSize(Top, TW, TH, Font);
	DrawText(Top, White, C.X - TW * 0.5f, 18.f, Font);

	APlayerController* PC = GetOwningPlayerController();
	const bool bRoundEnd = G->Phase == EBrechePhase::RoundEnd;
	const bool bInRound = G->Phase == EBrechePhase::Prep || G->Phase == EBrechePhase::Action ||
		G->Phase == EBrechePhase::Planted;
	if (bRoundEnd || (bInRound && PC && PC->IsInputKeyDown(EKeys::Tab)))
	{
		DrawScoreboard(*G, Font);
		return;
	}
	if (G->Phase == EBrechePhase::Prep && G->PhaseLeft > 3.f)
	{
		const FString Hint = TEXT("N : passer la préparation");
		GetTextSize(Hint, TW, TH, Font);
		DrawText(Hint, White, C.X - TW * 0.5f, 18.f + TH + 10.f, Font);
	}

	ABrechePlayer* P = G->Player;
	if (P && P->bAlive)
	{
		// Crosshair: the gap follows the spread, it fades when aiming.
		const FBrecheWeapon& Wp = P->Weapon();
		const float Gap = 6.f + (Wp.Data->Spread + Wp.Bloom) * 6.f * (1.f - P->Ads);
		const FLinearColor Cross(1, 1, 1, 0.85f * (1.f - P->Ads));
		DrawLine(C.X - Gap - 8.f, C.Y, C.X - Gap, C.Y, Cross, 2.f);
		DrawLine(C.X + Gap, C.Y, C.X + Gap + 8.f, C.Y, Cross, 2.f);
		DrawLine(C.X, C.Y - Gap - 8.f, C.X, C.Y - Gap, Cross, 2.f);
		DrawLine(C.X, C.Y + Gap, C.X, C.Y + Gap + 8.f, Cross, 2.f);
		if (G->Clock < G->HitMarkerUntil)
		{
			const FLinearColor M = G->bHitMarkerHead ? FLinearColor(1, 0.25f, 0.2f) : White;
			for (int32 Sx = -1; Sx <= 1; Sx += 2)
			{
				for (int32 Sy = -1; Sy <= 1; Sy += 2)
				{
					DrawLine(C.X + Sx * 5.f, C.Y + Sy * 5.f, C.X + Sx * 11.f, C.Y + Sy * 11.f, M, 2.f);
				}
			}
		}
		// Bottom left: health and wounds. Bottom right: weapon and ammo.
		DrawText(FString::Printf(TEXT("%s   %d PV"), *P->Op->Name, FMath::CeilToInt(P->Health)), White, 30.f, H - 60.f, Font, 1.4f);
		FString Wounds;
		if (P->bLegWound) Wounds += TEXT("jambe");
		if (P->bArmWound) Wounds += Wounds.IsEmpty() ? TEXT("bras") : TEXT(", bras");
		if (!Wounds.IsEmpty())
		{
			DrawText(TEXT("Blessé : ") + Wounds, FLinearColor(1, 0.45f, 0.35f), 30.f, H - 88.f, Font);
		}
		const FString Ammo = Wp.Reloading()
			? FString::Printf(TEXT("%s   Rechargement..."), *Wp.Data->Name)
			: FString::Printf(TEXT("%s   %d / %d"), *Wp.Data->Name, Wp.Ammo, Wp.Reserve);
		GetTextSize(Ammo, TW, TH, Font, 1.4f);
		DrawText(Ammo, White, W - TW - 30.f, H - 60.f, Font, 1.4f);
		if (!P->InteractHint.IsEmpty())
		{
			GetTextSize(P->InteractHint, TW, TH, Font);
			DrawText(P->InteractHint, White, C.X - TW * 0.5f, C.Y + 60.f, Font);
			if (P->InteractProgress > 0.f)
			{
				DrawRect(FLinearColor(0, 0, 0, 0.5f), C.X - 120.f, C.Y + 90.f, 240.f, 8.f);
				DrawRect(White, C.X - 120.f, C.Y + 90.f, 240.f * P->InteractProgress, 8.f);
			}
		}
		// Hurt: a red edge on the side the shot came from.
		if (P->DamageFlash > 0.f)
		{
			const FLinearColor Red(0.8f, 0.05f, 0.05f, 0.45f * P->DamageFlash);
			const FVector Local = P->GetActorTransform().InverseTransformVectorNoScale(P->DamageDir);
			if (Local.Y > 0.3f) DrawRect(Red, W - 40.f, 0, 40.f, H);
			else if (Local.Y < -0.3f) DrawRect(Red, 0, 0, 40.f, H);
			else if (Local.X < 0.f) DrawRect(Red, 0, H - 40.f, W, 40.f);
			else DrawRect(Red, 0, 0, W, 40.f);
		}
	}
	else if (G->Phase != EBrechePhase::RoundEnd && G->Phase != EBrechePhase::MatchEnd)
	{
		if (P)
		{
			const ABrecheCombatant* Target = P->GetSpectateTarget();
			const FString Status = Target ? TEXT("Spectateur : ") + Target->DisplayName : TEXT("Éliminé");
			const FString Hint = Target ? TEXT("Clic gauche : suivant   ·   Clic droit : précédent") : TEXT("Aucun coéquipier en vie");
			GetTextSize(Status, TW, TH, Font, 1.3f);
			DrawText(Status, White, C.X - TW * 0.5f, H - 92.f, Font, 1.3f);
			GetTextSize(Hint, TW, TH, Font);
			DrawText(Hint, White, C.X - TW * 0.5f, H - 58.f, Font);
		}
	}
	if (G->Phase == EBrechePhase::RoundEnd || G->Phase == EBrechePhase::MatchEnd)
	{
		const FString R = G->Phase == EBrechePhase::MatchEnd
			? FString::Printf(TEXT("Match terminé  %d - %d"), G->TeamScore[0], G->TeamScore[1])
			: G->LastRoundText;
		GetTextSize(R, TW, TH, Font, 2.f);
		DrawText(R, White, C.X - TW * 0.5f, C.Y - 120.f, Font, 2.f);
	}
}

void ABrecheHUD::DrawScoreboard(const ABrecheGameMode& Game, UFont* Font)
{
	const float Width = Canvas->SizeX, Height = Canvas->SizeY;
	const float Scale = FMath::Min3(Width / 840.f, Height / 540.f, 1.35f);
	const float X = (Width - 760.f * Scale) * 0.5f;
	const float Y = (Height - 408.f * Scale) * 0.5f;
	const FLinearColor White(0.94f, 0.97f, 1.f);
	const FLinearColor Muted(0.68f, 0.74f, 0.80f);
	const FLinearColor Teams[] = {FLinearColor(0.48f, 0.78f, 1.f), FLinearColor(1.f, 0.57f, 0.51f)};
	const float Columns[] = {20.f, 297.f, 513.f, 588.f, 676.f};

	DrawRect(FLinearColor(0.018f, 0.028f, 0.044f, 0.96f), X, Y, 760.f * Scale, 408.f * Scale);
	const auto TextAt = [&](const FString& Text, float Left, float Top, const FLinearColor& Color, float Size = 1.f)
	{
		DrawText(Text, Color, X + Left * Scale, Y + Top * Scale, Font, Size * Scale);
	};
	TextAt(TEXT("TABLEAU DES SCORES"), Columns[0], 14.f, White, 1.32f);
	const FString Subtitle = Game.Phase == EBrechePhase::RoundEnd
		? Game.LastRoundText : FString::Printf(TEXT("Manche %d"), Game.Round);
	TextAt(Subtitle, Columns[0], 42.f, Muted);

	const TCHAR* Headers[] = {TEXT("JOUEUR"), TEXT("OPÉRATEUR"), TEXT("ÉLIM."), TEXT("MORTS"), TEXT("SCORE")};
	for (int32 Column = 0; Column < static_cast<int32>(UE_ARRAY_COUNT(Headers)); ++Column)
	{
		TextAt(Headers[Column], Columns[Column], 70.f, Muted);
	}

	const EBrecheSide PlayerSide = Game.Player ? Game.Player->Side : Game.PlayerSide;
	float Top = 97.f;
	for (int32 Team = 0; Team < 2; ++Team)
	{
		const EBrecheSide Side = Team == 0 ? PlayerSide : OtherSide(PlayerSide);
		const TCHAR* SideName = Side == EBrecheSide::Attack ? TEXT("ATTAQUE") : TEXT("DÉFENSE");
		TextAt(FString::Printf(TEXT("%s · %s · %d"), Team == 0 ? TEXT("VOUS") : TEXT("EUX"),
			SideName, Game.TeamScore[Team]), Columns[0], Top, Teams[Team]);
		Top += 22.f;
		for (const ABrecheCombatant* Member : Game.Combatants)
		{
			if (!IsValid(Member) || Member->Side != Side)
			{
				continue;
			}
			const FBrecheStat* Previous = Game.Stats.Find(Member->DisplayName);
			// This view is only used through RoundEnd. Unreal collects this round when
			// leaving RoundEnd, so add its live counters to completed rounds exactly once.
			const int32 Kills = Member->Kills + (Previous ? Previous->Kills : 0);
			const int32 Deaths = Member->Deaths + (Previous ? Previous->Deaths : 0);
			const int32 Score = Member->Score + (Previous ? Previous->Score : 0);
			const FLinearColor Color = Member->bAlive ? White : Muted;
			const TCHAR* PlayerMark = Member->bIsPlayer ? TEXT("  (vous)") : TEXT("");
			TextAt(Member->DisplayName + PlayerMark, Columns[0], Top, Color);
			TextAt(Member->Op ? Member->Op->Name : FString(TEXT("—")), Columns[1], Top, Color);
			TextAt(FString::FromInt(Kills), Columns[2], Top, Color);
			TextAt(FString::FromInt(Deaths), Columns[3], Top, Color);
			TextAt(FString::FromInt(Score), Columns[4], Top, Color);
			Top += 23.f;
		}
		Top += 13.f;
	}
}
