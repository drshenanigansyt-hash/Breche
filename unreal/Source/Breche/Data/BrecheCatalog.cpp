#include "Data/BrecheCatalog.h"

namespace
{
	FWeaponData W(FName Id, const TCHAR* Name, const TCHAR* Kind, float Damage, float Rpm, int32 Mag, int32 Reserve, float Reload,
		bool bAuto, int32 Pellets, float Spread, float AdsSpread, float Recoil, float RecoilH, float Range, float WallDamage,
		float Zoom, FName Sound, TArray<float> Drift)
	{
		FWeaponData D;
		D.Id = Id; D.Name = Name; D.Kind = Kind; D.Damage = Damage; D.Rpm = Rpm; D.Mag = Mag; D.Reserve = Reserve;
		D.Reload = Reload; D.bAuto = bAuto; D.Pellets = Pellets; D.Spread = Spread; D.AdsSpread = AdsSpread;
		D.Recoil = Recoil; D.RecoilH = RecoilH; D.Range = Range; D.WallDamage = WallDamage; D.Zoom = Zoom;
		D.Sound = Sound; D.Drift = MoveTemp(Drift);
		return D;
	}

	const TMap<FName, FWeaponData>& Weapons()
	{
		static const TMap<FName, FWeaponData> Map = []
		{
			TMap<FName, FWeaponData> M;
			auto Add = [&M](FWeaponData D) { M.Add(D.Id, MoveTemp(D)); };
			Add(W("fa9", TEXT("FA-9"), TEXT("Fusil d'assaut"), 41, 740, 30, 150, 2.5f, true, 1, 1.6f, 0.15f, 0.55f, 0.28f, 32, 1.0f, 1.4f, "shot_rifle", {0.25f, 0.9f, -0.75f, 0.5f}));
			Add(W("k21", TEXT("K-21"), TEXT("Carabine bullpup"), 37, 820, 30, 150, 2.3f, true, 1, 1.5f, 0.12f, 0.45f, 0.3f, 30, 1.0f, 1.5f, "shot_rifle", {-0.2f, -0.85f, 0.65f, -0.4f}));
			Add(W("pm45", TEXT("PM-45"), TEXT("Pistolet-mitrailleur"), 31, 880, 32, 160, 2.1f, true, 1, 1.4f, 0.2f, 0.4f, 0.32f, 20, 0.8f, 1.25f, "shot_smg", {0.4f, -0.7f, 0.85f, -0.55f}));
			Add(W("cal12", TEXT("Calibre 12"), TEXT("Fusil à pompe"), 18, 75, 7, 35, 3.4f, false, 8, 4.5f, 3.2f, 3.2f, 0.8f, 9, 2.5f, 1.15f, "shot_shotgun", {0.f}));
			Add(W("v762", TEXT("Verrou 7.62"), TEXT("Fusil à verrou"), 95, 48, 5, 30, 3.0f, false, 1, 3.0f, 0.0f, 3.5f, 0.4f, 60, 2.0f, 2.6f, "shot_heavy", {0.f}));
			Add(W("p9", TEXT("P-9"), TEXT("Pistolet"), 34, 400, 15, 60, 1.7f, false, 1, 1.2f, 0.2f, 1.1f, 0.3f, 15, 0.7f, 1.2f, "shot_pistol", {0.15f}));
			Add(W("m44", TEXT("Massue .44"), TEXT("Revolver"), 62, 150, 6, 30, 2.6f, false, 1, 1.4f, 0.15f, 2.6f, 0.5f, 20, 1.5f, 1.25f, "shot_heavy", {-0.2f}));
			return M;
		}();
		return Map;
	}

	FOperatorData O(FName Id, FName Look, const TCHAR* Body, const TCHAR* Name, EBrecheSide Side, int32 Armor, int32 Speed,
		FLinearColor Color, TArray<FName> Primaries, TArray<FName> Secondaries, FName Unique, int32 UniqueCount, FName Extra,
		int32 ExtraCount, const TCHAR* Bio)
	{
		FOperatorData D;
		D.Id = Id; D.Look = Look; D.Body = Body; D.Name = Name; D.Side = Side; D.Armor = Armor; D.Speed = Speed;
		D.Color = Color; D.Primaries = MoveTemp(Primaries); D.Secondaries = MoveTemp(Secondaries); D.Unique = Unique;
		D.UniqueCount = UniqueCount; D.Extra = Extra; D.ExtraCount = ExtraCount; D.Bio = Bio;
		return D;
	}

	const TMap<FName, FOperatorData>& Operators()
	{
		static const TMap<FName, FOperatorData> Map = []
		{
			TMap<FName, FOperatorData> M;
			auto Add = [&M](FOperatorData D) { M.Add(D.Id, MoveTemp(D)); };
			const EBrecheSide A = EBrecheSide::Attack, D = EBrecheSide::Defense;
			Add(O("torche", "torche", TEXT("M"), TEXT("TORCHE"), A, 2, 2, FLinearColor(0.95f, 0.45f, 0.1f), {"fa9", "cal12"}, {"p9"}, "lance", 1, "breach", 2,
				TEXT("Spécialiste de l'ouverture lourde. Sa lance thermique découpe même les murs renforcés.")));
			Add(O("radar", "radar", TEXT("F"), TEXT("RADAR"), A, 1, 3, FLinearColor(0.2f, 0.8f, 0.95f), {"k21", "v762"}, {"m44"}, "sonar", 2, "frag", 2,
				TEXT("Éclaireuse rapide. Ses balises sonar révèlent les défenseurs à travers les murs.")));
			Add(O("recrue_atk", "recrue", TEXT(""), TEXT("RECRUE"), A, 2, 2, FLinearColor(0.6f, 0.65f, 0.7f), {"fa9", "k21", "cal12"}, {"p9"}, "breach", 1, "smoke", 2,
				TEXT("Polyvalent, sans gadget spécial. Une charge de brèche en plus et deux fumigènes.")));
			Add(O("rempart", "rempart", TEXT("M"), TEXT("REMPART"), D, 3, 1, FLinearColor(0.85f, 0.75f, 0.2f), {"pm45", "cal12"}, {"p9"}, "shield", 2, "wire", 2,
				TEXT("Ingénieur blindé. Renforce deux fois plus vite, apporte 4 renforts et pose des boucliers.")));
			Add(O("grelot", "grelot", TEXT("F"), TEXT("GRELOT"), D, 2, 2, FLinearColor(0.85f, 0.25f, 0.3f), {"pm45", "cal12"}, {"m44"}, "tripwire", 3, "impact", 2,
				TEXT("Piégeuse. Ses fils d'alarme sonnent et trahissent les attaquants qui passent.")));
			Add(O("recrue_def", "recrue", TEXT(""), TEXT("RECRUE"), D, 2, 2, FLinearColor(0.6f, 0.65f, 0.7f), {"pm45", "cal12", "k21"}, {"p9"}, "wire", 1, "impact", 2,
				TEXT("Polyvalent, sans gadget spécial. Un barbelé en plus.")));
			return M;
		}();
		return Map;
	}

	const TMap<FName, FGadgetData>& Gadgets()
	{
		static const TMap<FName, FGadgetData> Map = []
		{
			TMap<FName, FGadgetData> M;
			auto Add = [&M](FName Id, const TCHAR* Name, const TCHAR* Hint) { M.Add(Id, FGadgetData{Id, Name, Hint}); };
			Add("lance", TEXT("Lance thermique"), TEXT("Posez-la sur un mur, même renforcé : 5 s plus tard, il est ouvert."));
			Add("sonar", TEXT("Balise sonar"), TEXT("Lancez-la : elle révèle les ennemis à 9 m pendant 9 s."));
			Add("breach", TEXT("Charge de brèche"), TEXT("Posez sur un mur ou une barricade, puis réappuyez pour faire sauter."));
			Add("frag", TEXT("Grenade"), TEXT("Explose 3 s après le lancer."));
			Add("shield", TEXT("Bouclier déployable"), TEXT("Couvert pare-balles posé devant vous."));
			Add("wire", TEXT("Barbelés"), TEXT("Ralentit fortement les attaquants qui le traversent."));
			Add("tripwire", TEXT("Fil d'alarme"), TEXT("À poser dans une porte : sonne et révèle l'attaquant qui passe."));
			Add("impact", TEXT("Grenade d'impact"), TEXT("Explose au contact : ouvre les murs fragiles."));
			Add("smoke", TEXT("Fumigène"), TEXT("Un épais nuage pendant 18 s : personne ne voit au travers."));
			return M;
		}();
		return Map;
	}
}

const FWeaponData& BrecheCatalog::Weapon(FName Id)
{
	const FWeaponData* D = Weapons().Find(Id);
	checkf(D, TEXT("Unknown weapon %s"), *Id.ToString());
	return *D;
}

const FOperatorData& BrecheCatalog::Operator(FName Id)
{
	const FOperatorData* D = Operators().Find(Id);
	checkf(D, TEXT("Unknown operator %s"), *Id.ToString());
	return *D;
}

const FGadgetData* BrecheCatalog::Gadget(FName Id)
{
	return Gadgets().Find(Id);
}

const TArray<FName>& BrecheCatalog::Roster(EBrecheSide Side)
{
	static const TArray<FName> Attack = {"torche", "radar", "recrue_atk"};
	static const TArray<FName> Defense = {"rempart", "grelot", "recrue_def"};
	return Side == EBrecheSide::Attack ? Attack : Defense;
}

const TArray<FString>& BrecheCatalog::BotNames()
{
	static const TArray<FString> Names = {TEXT("Lynx"), TEXT("Orage"), TEXT("Silex"), TEXT("Cobalt"), TEXT("Brume"), TEXT("Faucon"),
		TEXT("Givre"), TEXT("Tison"), TEXT("Zinc"), TEXT("Ardoise"), TEXT("Mistral"), TEXT("Pivert")};
	return Names;
}

float BrecheCatalog::HealthFor(int32 Armor)
{
	static const float T[] = {100.f, 100.f, 115.f, 130.f};
	return T[FMath::Clamp(Armor, 0, 3)];
}

float BrecheCatalog::SpeedFor(int32 Speed)
{
	static const float T[] = {1.f, 0.94f, 1.02f, 1.1f};
	return T[FMath::Clamp(Speed, 0, 3)];
}
