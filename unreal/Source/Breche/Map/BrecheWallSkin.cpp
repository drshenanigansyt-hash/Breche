#include "Map/BrecheWallSkin.h"

// Port of scripts/map/wall_skin.gd: same names, same order, same constants. Godot's FastNoiseLite
// (OpenSimplex2, frequency 0.01) becomes Perlin noise at the same frequency.

namespace
{
	// Floors and barricades: depth stops of a fracture (fraction of half the thickness) and how far each
	// one sticks out past the face outline (metres for a 0.2 m wall). Walls use stepped layers (Steps).
	const double Depths[] = {-1.0, -0.83, -0.63, 0.0, 0.63, 0.83, 1.0};
	const double Spall[] = {0.0, 0.012, 0.028, 0.044, 0.028, 0.012, 0.0};
	// Interior wall studs, on the timber bands that the wall material paints in the core.
	const double StudStep = 1.0 / 2.6;
	const double StudStart = 0.2 / 2.6;
	const double StudHalf = 0.024;
	// Outline roughness in field units. Below 0.5, so intact and open areas never flip.
	const double Noise = 0.14;
	// Cell sides in corner order: bottom, right, top, left.
	const FIntPoint Sides[] = {FIntPoint(0, -1), FIntPoint(1, 0), FIntPoint(0, 1), FIntPoint(-1, 0)};

	double FractureNoise(double X, double Y)
	{
		return FMath::PerlinNoise2D(FVector2D(X, Y) * 0.01);
	}

	double Angle(const FVector2D& V)
	{
		return FMath::Atan2(V.Y, V.X);
	}

	double PosMod(double X, double M)
	{
		const double R = FMath::Fmod(X, M);
		return R < 0.0 ? R + M : R;
	}

	FVector2D Lerp2(const FVector2D& A, const FVector2D& B, double T)
	{
		return A + (B - A) * T;
	}

	double Smoothstep(double A, double B, double X)
	{
		const double T = FMath::Clamp((X - A) / (B - A), 0.0, 1.0);
		return T * T * (3.0 - 2.0 * T);
	}

	double Sign(double X)
	{
		return X > 0.0 ? 1.0 : (X < 0.0 ? -1.0 : 0.0);
	}
}

const FLinearColor FBrecheWallSkin::Rim(1.f, 0.f, 0.f, 1.f);
const FLinearColor FBrecheWallSkin::SkinLayer(0.f, 1.f, 1.f, 1.f);
const FLinearColor FBrecheWallSkin::Core(0.f, 1.f, 0.f, 1.f);
const FLinearColor FBrecheWallSkin::Wood(1.f, 1.f, 0.f, 1.f);

double FBrecheWallSkin::CutDistance(const FVector2D& P, const FBox2D& Rect, int32 Material, double Seed)
{
	// The rectangle only stores the centre and scale of a fracture. Its outline comes from a pressure
	// bulb, material grain and a few longer fault lines.
	const FVector2D Extent = Rect.GetExtent();
	const FVector2D Center = Rect.GetCenter();
	const FVector2D Offset = P - Center;
	const bool bPassage = Extent.Y >= 0.9 && Material < 2 && Rect.Min.Y < 0.25;
	const double Phase = Seed + Center.X * 5.7 + Center.Y * 9.3;
	const double Scale = FMath::Min(Extent.X, Extent.Y);
	FVector2D U = Offset / Extent;
	if (bPassage)
	{
		// The lower section breaks through to the floor. A sloping crown and a shifted waist keep the
		// opening from mirroring itself.
		U.X += 0.105 * FMath::Sin(Phase + U.Y * 3.1) + 0.085 * U.Y;
		U.Y *= U.Y > 0.0 ? 0.745 : 0.48;
		U.X *= 0.85;
	}
	const double A = Angle(U);
	const double Large = FMath::Sin(3.0 * A + Phase) * 0.073 + FMath::Sin(5.0 * A - Phase * 0.8) * 0.06;
	const double Fine = FractureNoise(P.X * 630.0 + Phase * 100.0, P.Y * 630.0);
	const double Coarse = FractureNoise(P.X * 335.0, P.Y * 335.0 + Phase * 100.0);
	double Jag = 0.095 * Coarse + 0.044 * Fine;
	if (Material == 1)
	{
		// Staggered courses fracture in short steps along the mortar.
		const double Course = P.Y / 0.164;
		const double BrickX = P.X / 0.218;
		const double Row = FMath::Floor(Course);
		const double Col = FMath::Floor(BrickX);
		const double Vertical = FMath::Lerp(FMath::Sin(Row * 4.3 + Phase), FMath::Sin((Row + 1.0) * 4.3 + Phase), Smoothstep(0.30, 0.70, Course - Row));
		const double Horizontal = FMath::Lerp(FMath::Cos(Col * 2.7 - Phase), FMath::Cos((Col + 1.0) * 2.7 - Phase), Smoothstep(0.32, 0.68, BrickX - Col));
		Jag = Jag * 0.42 + 0.058 * FMath::Lerp(Vertical, Horizontal, Smoothstep(0.4, 0.86, FMath::Abs(U.Y)));
	}
	else if (Material >= 2)
	{
		Jag = Fine * 0.028 + 0.072 * FractureNoise(P.X * 180.0, P.Y * 1600.0 + Phase * 100.0);
	}
	double D = (U.Size() - 1.0 - Large) * Scale + Jag * FMath::Min(1.0, Scale * 3.0);
	if (bPassage)
	{
		// Reserve clearance for the character inside the broken contour.
		const FVector2D Inner(FMath::Abs(Offset.X / 0.73), FMath::Abs((P.Y - 0.98) / 1.14));
		const double Clearance = (FMath::Pow(FMath::Pow(Inner.X, 6.0) + FMath::Pow(Inner.Y, 6.0), 1.0 / 6.0) - 1.0) * 0.72 + Jag * 0.24;
		D = FMath::Min(D, Clearance);
	}
	return D;
}

double FBrecheWallSkin::CutDistanceAll(const FVector2D& P) const
{
	double D = TNumericLimits<double>::Max();
	for (const FBox2D& R : Cuts)
	{
		D = FMath::Min(D, CutDistance(P, R, Kind, SeedOffset.X));
	}
	return D;
}

void FBrecheWallSkin::Build(const TArray<float>& InHp, int32 InCols, int32 InRows, const FVector2D& InCell, double Thickness,
	double NoiseSeed, int32 InKind, double InMetalSide, const TArray<FBox2D>& Shapes, const TSet<int32>& CutCells,
	const TMap<int32, FVector>& InDents)
{
	Dents = InDents;
	Subdivisions = Shapes.Num() > 0 ? 7 : 4;
	Cuts = Shapes;
	Carved = CutCells;
	Hp = InHp;
	Kind = InKind;
	MetalSide = InMetalSide;
	Cols = InCols;
	Rows = InRows;
	Cell = InCell;
	Half = Thickness * 0.5;
	SeedOffset = FVector2D(NoiseSeed, NoiseSeed * 0.61 + 3.7);
	SpallScale = FMath::Clamp(Half / 0.1, 0.35, 1.3);
	Nx = Cols * Subdivisions + 1;
	Samples.Init(TNumericLimits<double>::Max(), Nx * (Rows * Subdivisions + 1));
	Modes.SetNum(Cols * Rows);
	Verts.Reset();
	Norms.Reset();
	Colors.Reset();
	for (int32 Y = 0; Y < Rows; ++Y)
	{
		for (int32 X = 0; X < Cols; ++X)
		{
			int32 Mode = -2;
			if (State(X, Y) >= 0)
			{
				Mode = Around(X, Y);
				bBroken = bBroken || Mode != 1;
			}
			Modes[Y * Cols + X] = Mode;
			if (Mode == 1)
			{
				FullCell(X, Y);
			}
			else if (Mode == -1)
			{
				MixedCell(X, Y);
			}
		}
	}
	SolidCount = Verts.Num();
	if (Kind == 0 && bBroken)
	{
		Studs();
	}
}

int32 FBrecheWallSkin::State(int32 X, int32 Y) const
{
	// 1 = solid, 0 = broken, -1 = no cell (opening or outside the panel).
	if (X < 0 || Y < 0 || X >= Cols || Y >= Rows)
	{
		return -1;
	}
	const float V = Hp[Y * Cols + X];
	if (V > 0.f)
	{
		return 1;
	}
	return V == 0.f ? 0 : -1;
}

int32 FBrecheWallSkin::Around(int32 X, int32 Y) const
{
	// 1 when the cell and its neighbours are all solid, 0 when all broken, -1 when the outline crosses it.
	if (Cuts.Num() > 0 && FMath::Abs(CutDistanceAll(FVector2D(X + 0.5, Y + 0.5) * Cell)) <= Cell.Size() * 0.91)
	{
		return -1;
	}
	int32 Seen = 0;
	for (int32 Dy = -1; Dy <= 1; ++Dy)
	{
		for (int32 Dx = -1; Dx <= 1; ++Dx)
		{
			const int32 V = State(X + Dx, Y + Dy);
			if (V == 1)
			{
				Seen |= 1;
			}
			else if (V == 0)
			{
				Seen |= 2;
			}
		}
	}
	if (Seen == 1)
	{
		return 1;
	}
	return Seen == 2 ? 0 : -1;
}

double FBrecheWallSkin::Field(const FVector2D& P) const
{
	// Solid above 0.5: cell values blended between cell centres (cells that do not exist are left out,
	// so frames and panel edges stay straight), plus a fixed noise for a broken look.
	const FVector2D G(P.X / Cell.X - 0.5, P.Y / Cell.Y - 0.5);
	const int32 Gx = FMath::FloorToInt32(G.X);
	const int32 Gy = FMath::FloorToInt32(G.Y);
	const double Fx = G.X - Gx;
	const double Fy = G.Y - Gy;
	double Sum = 0.0;
	double Weight = 0.0;
	for (int32 K = 0; K < 4; ++K)
	{
		const bool bRight = (K & 1) == 1;
		const bool bUp = (K & 2) == 2;
		const int32 Cx = Gx + (bRight ? 1 : 0);
		const int32 Cy = Gy + (bUp ? 1 : 0);
		int32 V = State(Cx, Cy);
		if (V < 0)
		{
			continue;
		}
		if (V == 0 && Carved.Num() > 0 && Carved.Contains(Cy * Cols + Cx))
		{
			V = 1;
		}
		const double W = (bRight ? Fx : 1.0 - Fx) * (bUp ? Fy : 1.0 - Fy);
		Sum += W * V;
		Weight += W;
	}
	const double Base = Weight > 0.000001 ? Sum / Weight : 1.0;
	const double Natural = Base + Noise * (Value(P * 11.0 + SeedOffset) * 0.7 + Value(P * 26.0 - SeedOffset) * 0.3);
	if (Cuts.Num() == 0)
	{
		return Natural;
	}
	// Signed distance keeps both sides of a cut on one stable contour.
	return FMath::Min(Natural, 0.5 + CutDistanceAll(P) * 4.0);
}

double FBrecheWallSkin::Value(const FVector2D& P)
{
	const FVector2D I(FMath::Floor(P.X), FMath::Floor(P.Y));
	FVector2D F = P - I;
	F = F * F * (FVector2D(3.0, 3.0) - F * 2.0);
	return FMath::Lerp(FMath::Lerp(Hash(I.X, I.Y), Hash(I.X + 1.0, I.Y), F.X),
		FMath::Lerp(Hash(I.X, I.Y + 1.0), Hash(I.X + 1.0, I.Y + 1.0), F.X), F.Y);
}

double FBrecheWallSkin::Hash(double X, double Y)
{
	return PosMod(FMath::Sin(X * 127.1 + Y * 311.7) * 43758.5453, 1.0) * 2.0 - 1.0;
}

FVector2D FBrecheWallSkin::Pos(int32 I, int32 J) const
{
	return FVector2D(I * Cell.X / Subdivisions, J * Cell.Y / Subdivisions);
}

double FBrecheWallSkin::Sample(int32 I, int32 J)
{
	double& S = Samples[J * Nx + I];
	if (S == TNumericLimits<double>::Max())
	{
		S = Field(Pos(I, J));
	}
	return S;
}

FVector2D FBrecheWallSkin::Cross(FIntPoint A, FIntPoint B)
{
	// Where the outline crosses between two samples. Same order on both sides of an edge, so
	// neighbours get the exact same point and the mesh stays closed.
	if (B.Y * Nx + B.X < A.Y * Nx + A.X)
	{
		Swap(A, B);
	}
	const double Fa = Sample(A.X, A.Y);
	const double Fb = Sample(B.X, B.Y);
	double T = FMath::Clamp((0.5 - Fa) / (Fb - Fa), 0.002, 0.998);
	const FVector2D Start = Pos(A.X, A.Y);
	const FVector2D End = Pos(B.X, B.Y);
	if (Cuts.Num() == 0)
	{
		return Lerp2(Start, End, T);
	}
	// Refine the actual contour on crossed edges without tessellating intact faces.
	double Lo = 0.0;
	double Hi = 1.0;
	for (int32 K = 0; K < 5; ++K)
	{
		if ((Field(Lerp2(Start, End, T)) > 0.5) == (Fa > 0.5))
		{
			Lo = T;
		}
		else
		{
			Hi = T;
		}
		T = (Lo + Hi) * 0.5;
	}
	return Lerp2(Start, End, FMath::Clamp(T, 0.001, 0.999));
}

void FBrecheWallSkin::Dent(const TArray<FVector2D>& C, const FVector& HitPoint)
{
	// Replace just the impacted face with a closed bowl. Its outer fan meets the four cell corners.
	// Inner rings expose chipped paint, gypsum and a dark core.
	const double Side = Sign(HitPoint.Z);
	const FVector Normal(0, 0, Side);
	const FVector2D Margin(0.004, 0.004);
	const FVector2D Center(FMath::Clamp(HitPoint.X, C[0].X + Margin.X, C[2].X - Margin.X), FMath::Clamp(HitPoint.Y, C[0].Y + Margin.Y, C[2].Y - Margin.Y));
	const double Depth = FMath::Min(Half * 0.73, 0.058);
	const double Radius = FMath::Min(0.078, FMath::Min(Cell.X, Cell.Y) * 0.39);
	const double Trace = Center.X * 31.7 + Center.Y * 59.1 + SeedOffset.X;
	constexpr int32 Count = 40;
	TArray<TArray<FVector>> Rings;
	for (int32 I = 0; I < Count; ++I)
	{
		const int32 Sector = I / 10;
		const FVector2D RimP = Lerp2(C[Sector], C[(Sector + 1) % 4], (I % 10) / 10.0);
		const FVector2D Ray = (RimP - Center).GetSafeNormal();
		const double A = Angle(Ray);
		const double Reach = FVector2D::Distance(RimP, Center);
		const double Chip = Hash(I, Trace);
		const double R = FMath::Min(Reach * 0.95, Radius * (0.89 + 0.12 * FMath::Sin(3.0 * A + Trace) + 0.085 * FMath::Sin(7.0 * A) + 0.12 * Chip));
		const double Ledge = FMath::Min(R * 0.8, Radius * (0.60 + 0.06 * FMath::Sin(4.0 * A) + 0.065 * Hash(Trace, I)));
		const double Throat = FMath::Min(Ledge * 0.74, Radius * (0.30 + 0.04 * FMath::Sin(3.0 * A + 0.44) + 0.02 * Hash(I + 8, Trace)));
		const FVector2D Profile[] = {FVector2D(R, 0), FVector2D(R * 0.88, 0.058 + Chip * 0.03), FVector2D(Ledge, 0.18 + 0.04 * FMath::Sin(5.0 * A)),
			FVector2D(Throat * 1.21, 0.38 + 0.04 * Hash(Trace, I + 3)), FVector2D(Throat, 0.72 + 0.05 * FMath::Cos(3.0 * A)), FVector2D(Throat * 0.63, 0.96)};
		TArray<FVector>& Ring = Rings.AddDefaulted_GetRef();
		for (const FVector2D& Pr : Profile)
		{
			const FVector2D V = Center + Ray * Pr.X;
			Ring.Add(FVector(V.X, V.Y, Side * (Half - Depth * Pr.Y)));
		}
	}
	const int32 First = Verts.Num();
	const FVector Apex(Center.X, Center.Y, Side * (Half - Depth));
	const FLinearColor CoreCode(0.f, 0.f, 1.f, 1.f);
	for (int32 I = 0; I < Count; ++I)
	{
		const TArray<FVector>& A = Rings[I];
		const TArray<FVector>& B = Rings[(I + 1) % Count];
		const int32 Sector = I / 10;
		const FVector2D U = Lerp2(C[Sector], C[(Sector + 1) % 4], (I % 10) / 10.0);
		const FVector2D V = Lerp2(C[Sector], C[(Sector + 1) % 4], (I % 10 + 1) / 10.0);
		Quad(FVector(U.X, U.Y, Side * Half), FVector(V.X, V.Y, Side * Half), B[0], A[0], Normal, FLinearColor::Black);
		for (int32 K = 0; K < A.Num() - 1; ++K)
		{
			const FLinearColor Code(0.f, 0.f, 0.21f + K * 0.15f, 1.f);
			Quad(A[K], B[K], B[K + 1], A[K + 1], Normal, Code);
		}
		Tri(A.Last(), B.Last(), Apex, CoreCode, CoreCode, CoreCode, Normal);
	}
	// Average across the crushed inner plaster, retaining facets at the torn lip.
	TMap<FVector, FVector> Shared;
	for (int32 I = First; I < Verts.Num(); ++I)
	{
		if (Colors[I].B > 0.3f)
		{
			Shared.FindOrAdd(Verts[I], FVector::ZeroVector) += Norms[I];
		}
	}
	for (int32 I = First; I < Verts.Num(); ++I)
	{
		if (Colors[I].B > 0.3f)
		{
			Norms[I] = FMath::Lerp(Norms[I], Shared[Verts[I]].GetSafeNormal(), 0.89).GetSafeNormal();
		}
	}
}

void FBrecheWallSkin::FullCell(int32 X, int32 Y)
{
	const TArray<FVector2D> C = {
		FVector2D(X * Cell.X, Y * Cell.Y), FVector2D((X + 1) * Cell.X, Y * Cell.Y),
		FVector2D((X + 1) * Cell.X, (Y + 1) * Cell.Y), FVector2D(X * Cell.X, (Y + 1) * Cell.Y)};
	const int32 Index = Y * Cols + X;
	if (const FVector* Hit = Dents.Find(Index))
	{
		Dent(C, *Hit);
		const double Rear = -Sign(Hit->Z);
		Quad(FVector(C[0].X, C[0].Y, Rear * Half), FVector(C[1].X, C[1].Y, Rear * Half),
			FVector(C[2].X, C[2].Y, Rear * Half), FVector(C[3].X, C[3].Y, Rear * Half), FVector(0, 0, Rear), FLinearColor::Black);
	}
	else
	{
		Face(C, {0, 0, 0, 0});
	}
	for (int32 Side = 0; Side < 4; ++Side)
	{
		const FIntPoint N = Sides[Side];
		if (State(X + N.X, Y + N.Y) < 0)
		{
			Frame(C[Side], C[(Side + 1) % 4], N);
		}
	}
}

void FBrecheWallSkin::MixedCell(int32 X, int32 Y)
{
	// Fully solid sub-squares of a row are merged into one quad.
	for (int32 B = 0; B < Subdivisions; ++B)
	{
		int32 RunStart = -1;
		for (int32 A = 0; A < Subdivisions; ++A)
		{
			if (SubSquare(X, Y, A, B))
			{
				if (RunStart < 0)
				{
					RunStart = A;
				}
			}
			else if (RunStart >= 0)
			{
				Run(X, Y, RunStart, A, B);
				RunStart = -1;
			}
		}
		if (RunStart >= 0)
		{
			Run(X, Y, RunStart, Subdivisions, B);
		}
	}
}

void FBrecheWallSkin::Run(int32 X, int32 Y, int32 A0, int32 A1, int32 B)
{
	const int32 I0 = X * Subdivisions + A0;
	const int32 I1 = X * Subdivisions + A1;
	const int32 J = Y * Subdivisions + B;
	Face({Pos(I0, J), Pos(I1, J), Pos(I1, J + 1), Pos(I0, J + 1)}, {0, 0, 0, 0});
}

bool FBrecheWallSkin::SubSquare(int32 X, int32 Y, int32 A, int32 B)
{
	// Emits the part of one sub-square that is solid. Returns true when all of it is (left to Run).
	const int32 I = X * Subdivisions + A;
	const int32 J = Y * Subdivisions + B;
	const FIntPoint Ids[] = {FIntPoint(I, J), FIntPoint(I + 1, J), FIntPoint(I + 1, J + 1), FIntPoint(I, J + 1)};
	double F[4];
	int32 Inside = 0;
	for (int32 K = 0; K < 4; ++K)
	{
		F[K] = Sample(Ids[K].X, Ids[K].Y);
		if (F[K] > 0.5)
		{
			Inside |= 1 << K;
		}
	}
	if (Inside == 0)
	{
		return false;
	}
	const bool OnSide[] = {B == 0, A == Subdivisions - 1, B == Subdivisions - 1, A == 0};
	for (int32 Side = 0; Side < 4; ++Side)
	{
		const FIntPoint N = Sides[Side];
		if (!OnSide[Side] || State(X + N.X, Y + N.Y) >= 0)
		{
			continue;
		}
		const int32 Q = (Side + 1) % 4;
		const bool bPIn = (Inside & (1 << Side)) != 0;
		const bool bQIn = (Inside & (1 << Q)) != 0;
		if (!bPIn && !bQIn)
		{
			continue;
		}
		const FVector2D Pa = bPIn ? Pos(Ids[Side].X, Ids[Side].Y) : Cross(Ids[Side], Ids[Q]);
		const FVector2D Pb = bQIn ? Pos(Ids[Q].X, Ids[Q].Y) : Cross(Ids[Side], Ids[Q]);
		Frame(Pa, Pb, N);
	}
	if (Inside == 15)
	{
		return true;
	}
	if ((Inside == 5 || Inside == 10) && (F[0] + F[1] + F[2] + F[3]) * 0.25 <= 0.5)
	{
		// Saddle with an open centre: two separate corners.
		for (int32 K = 0; K < 4; ++K)
		{
			if ((Inside & (1 << K)) == 0)
			{
				continue;
			}
			const FVector2D EIn = Cross(Ids[(K + 3) % 4], Ids[K]);
			const FVector2D EOut = Cross(Ids[K], Ids[(K + 1) % 4]);
			Face({EIn, Pos(Ids[K].X, Ids[K].Y), EOut}, {1, 0, 1});
			Cut(EOut, EIn);
		}
		return false;
	}
	// Walk the corners counter-clockwise: the solid polygon, with the outline crossings in between.
	TArray<FVector2D> Pts;
	TArray<uint8> RimFlags;
	for (int32 K = 0; K < 4; ++K)
	{
		const int32 Next = (K + 1) % 4;
		const bool bKIn = (Inside & (1 << K)) != 0;
		if (bKIn)
		{
			Pts.Add(Pos(Ids[K].X, Ids[K].Y));
			RimFlags.Add(0);
		}
		if (bKIn != ((Inside & (1 << Next)) != 0))
		{
			Pts.Add(Cross(Ids[K], Ids[Next]));
			RimFlags.Add(1);
		}
	}
	Face(Pts, RimFlags);
	const int32 Count = Pts.Num();
	for (int32 M = 0; M < Count; ++M)
	{
		if (RimFlags[M] == 1 && RimFlags[(M + 1) % Count] == 1)
		{
			Cut(Pts[M], Pts[(M + 1) % Count]);
		}
	}
	return false;
}

void FBrecheWallSkin::Face(const TArray<FVector2D>& Pts, const TArray<uint8>& RimFlags)
{
	// Front and back paint of a convex polygon.
	for (const double Side : {1.0, -1.0})
	{
		const double Z = Side * Half;
		const FVector Normal(0, 0, Side);
		for (int32 K = 1; K < Pts.Num() - 1; ++K)
		{
			Tri(FVector(Pts[0].X, Pts[0].Y, Z), FVector(Pts[K].X, Pts[K].Y, Z), FVector(Pts[K + 1].X, Pts[K + 1].Y, Z),
				RimFlags[0] == 1 ? Rim : FLinearColor::Black, RimFlags[K] == 1 ? Rim : FLinearColor::Black,
				RimFlags[K + 1] == 1 ? Rim : FLinearColor::Black, Normal);
		}
	}
}

void FBrecheWallSkin::Frame(const FVector2D& A, const FVector2D& B, FIntPoint N)
{
	// Straight edge along a door, window or panel border.
	Quad(FVector(A.X, A.Y, -Half), FVector(B.X, B.Y, -Half), FVector(B.X, B.Y, Half), FVector(A.X, A.Y, Half),
		FVector(N.X, N.Y, 0), FLinearColor::Black);
}

void FBrecheWallSkin::Cut(const FVector2D& A, const FVector2D& B)
{
	// Fracture wall under an outline segment A -> B (solid on the left), one strip per layer: layers that
	// break at different depths leave ledges facing the room.
	const FVector2D D = B - A;
	if (D.SizeSquared() < 0.0000001)
	{
		return;
	}
	const FVector Out = FVector(D.Y, -D.X, 0).GetSafeNormal();
	const TArray<FVector> Pa = Profile(A);
	const TArray<FVector> Pb = Profile(B);
	for (int32 K = 0; K < Pa.Num() - 1; ++K)
	{
		const double Dz = Pa[K + 1].Z - Pa[K].Z + Pb[K + 1].Z - Pb[K].Z;
		const double Grow = FVector::DotProduct(Pa[K + 1] - Pa[K] + Pb[K + 1] - Pb[K], Out);
		const FVector Normal = Out * Dz - FVector(0, 0, Grow);
		if (Normal.SizeSquared() < 0.00000001)
		{
			continue;
		}
		const FLinearColor Color = FMath::Max(FMath::Abs(Pa[K].Z), FMath::Abs(Pa[K + 1].Z)) > 0.7 * Half ? SkinLayer : Core;
		Quad(Pa[K], Pb[K], Pb[K + 1], Pa[K + 1], Normal, Color);
	}
	if (MetalSide != 0.0 && Layer((A + B) * 0.5, 5) > 0.53)
	{
		Flap(A, B, Out);
	}
}

const TArray<FVector>& FBrecheWallSkin::Profile(const FVector2D& P)
{
	// Fracture points of one outline point, from the back face to the front face.
	if (const TArray<FVector>* Found = Profiles.Find(P))
	{
		return *Found;
	}
	const FVector2D Dir = SpallDir(P);
	TArray<FVector> Pts;
	const double EdgeScale = Kind == 0 ? 0.46 : 0.59;
	for (const FVector2D& S : Steps(P))
	{
		const double O = S.Y * SpallScale * EdgeScale;
		Pts.Add(FVector(P.X + Dir.X * O, P.Y + Dir.Y * O, S.X * Half));
	}
	return Profiles.Add(P, MoveTemp(Pts));
}

TArray<FVector2D> FBrecheWallSkin::Steps(const FVector2D& P) const
{
	// (depth, metres past the outline) per layer change.
	if (Kind == 0)
	{
		// Finish coat, plaster board (each side breaks on its own line), then the cavity.
		const double Back = 0.008 + 0.06 * Layer(P, 1);
		const double CoreW = 0.004 + 0.05 * Layer(P, 2);
		const double Front = 0.008 + 0.06 * Layer(P, 3);
		return {FVector2D(-1, 0), FVector2D(-0.88, 0), FVector2D(-0.88, Back), FVector2D(-0.66, Back),
			FVector2D(-0.66, CoreW), FVector2D(0.66, CoreW), FVector2D(0.66, Front), FVector2D(0.88, Front), FVector2D(0.88, 0), FVector2D(1, 0)};
	}
	if (Kind == 1)
	{
		// Three rows of bricks, each brick pulled back or sticking out on its own.
		const double W1 = Brick(P, 1);
		const double W2 = Brick(P, 2);
		const double W3 = Brick(P, 3);
		return {FVector2D(-1, 0), FVector2D(-0.9, 0), FVector2D(-0.9, W1), FVector2D(-0.3, W1),
			FVector2D(-0.3, W2), FVector2D(0.3, W2), FVector2D(0.3, W3), FVector2D(0.9, W3), FVector2D(0.9, 0), FVector2D(1, 0)};
	}
	TArray<FVector2D> Out;
	for (int32 K = 0; K < UE_ARRAY_COUNT(Depths); ++K)
	{
		Out.Add(FVector2D(Depths[K], Spall[K] * (0.4 + 0.6 * (Hash(P.X * 61.0 + K * 7.3, P.Y * 59.0) + 1.0))));
	}
	return Out;
}

double FBrecheWallSkin::Layer(const FVector2D& P, int32 L) const
{
	// Slow noise in [0, 1] for one layer, so a ledge widens and narrows along the hole.
	return FMath::Clamp(0.5 + 0.6 * Value(P * 6.5 + FVector2D(L * 17.3, L * 9.1) + SeedOffset), 0.0, 1.0);
}

double FBrecheWallSkin::Brick(const FVector2D& P, int32 Row) const
{
	// Same offset over a whole brick (21 x 8 cm, half-brick bond), different in each row of the thickness.
	const int32 Course = FMath::FloorToInt32(P.Y / 0.08);
	const int32 BrickI = FMath::FloorToInt32(P.X / 0.21 + 0.5 * (Course & 1));
	return 0.008 + 0.06 * (0.5 + 0.5 * Hash(BrickI * 1.7 + Row * 31.3, Course * 2.3 + SeedOffset.X));
}

void FBrecheWallSkin::Flap(const FVector2D& A, const FVector2D& B, const FVector& Out)
{
	// Reinforcement sheet torn along the outline and bent away from the wall on its side.
	const double Z = MetalSide * Half;
	const double La = 0.006 + 0.076 * Layer(A, 5);
	const double Lb = 0.006 + 0.076 * Layer(B, 5);
	const FVector2D Da = SpallDir(A);
	const FVector2D Db = SpallDir(B);
	const FVector A0(A.X, A.Y, Z);
	const FVector B0(B.X, B.Y, Z);
	const FVector A1(A.X + Da.X * La * 0.5, A.Y + Da.Y * La * 0.5, Z + MetalSide * La * 0.85);
	const FVector B1(B.X + Db.X * Lb * 0.5, B.Y + Db.Y * Lb * 0.5, Z + MetalSide * Lb * 0.85);
	const FVector Normal = FVector(0, 0, MetalSide) - Out * 0.6;
	Quad(A0, B0, B1, A1, Normal, Core);
	Quad(A0, B0, B1, A1, -Normal, Core);
}

int32 FBrecheWallSkin::OpenAt(double X, double Y) const
{
	// Open (0), solid (1) or no cell (-1) at a point, using the cell modes to skip the field when possible.
	const int32 Cx = FMath::Clamp(FMath::FloorToInt32(X / Cell.X), 0, Cols - 1);
	const int32 Cy = FMath::Clamp(FMath::FloorToInt32(Y / Cell.Y), 0, Rows - 1);
	const int32 Mode = Modes[Cy * Cols + Cx];
	if (Mode == -2)
	{
		return -1;
	}
	if (Mode != -1)
	{
		return Mode;
	}
	return Field(FVector2D(X, Y)) > 0.5 ? 1 : 0;
}

void FBrecheWallSkin::Studs()
{
	// Wooden studs inside interior walls: whole across a small hole, snapped stubs across a big one.
	const double Width = Cols * Cell.X;
	const double Step = Cell.Y / Subdivisions;
	const int32 Count = Rows * Subdivisions;
	int32 K = 0;
	double X = StudStart;
	while (X < Width - 0.04)
	{
		if (X > 0.04)
		{
			TArray<int32> Line;
			for (int32 J = 0; J <= Count; ++J)
			{
				Line.Add(OpenAt(X, J * Step));
			}
			int32 J0 = -1;
			for (int32 J = 0; J < Count + 2; ++J)
			{
				const bool bOpen = J <= Count && Line[J] == 0;
				if (bOpen && J0 < 0)
				{
					J0 = J;
				}
				else if (!bOpen && J0 >= 0)
				{
					Stud(X, K, Line, J0, J - 1, Step, Count);
					J0 = -1;
				}
			}
		}
		X += StudStep;
		K += 1;
	}
}

void FBrecheWallSkin::Stud(double X, int32 K, const TArray<int32>& Line, int32 J0, int32 J1, double Step, int32 Count)
{
	const double Bottom = J0 == 0 ? 0.0 : (Line[J0 - 1] == 1 ? (J0 - 1) * Step : -1.0);
	const double Top = J1 == Count ? Count * Step : (Line[J1 + 1] == 1 ? (J1 + 1) * Step : -1.0);
	if (Bottom < 0.0 && Top < 0.0)
	{
		return;
	}
	const double R1 = 0.5 + 0.5 * Hash(K * 3.1 + 0.7, J0 * 1.9 + SeedOffset.X);
	const double R2 = 0.5 + 0.5 * Hash(K * 5.3 + 2.1, J1 * 2.7 + SeedOffset.Y);
	const double Gap = (J1 - J0 + 1) * Step;
	if (Bottom >= 0.0 && Top >= 0.0 && Gap < 0.55 && CutDistanceAll(FVector2D(X, (J0 + J1) * 0.5 * Step)) > 0.0)
	{
		Beam(X, Bottom, Top, false, R1, R2);
		return;
	}
	// Stubs stay short where people walk through: on the floor plate and hanging over a breach.
	const double Rise = J0 == 0 ? 0.07 : 0.16;
	if (Bottom >= 0.0)
	{
		Beam(X, Bottom, J0 * Step + FMath::Clamp(Gap * (0.12 + 0.3 * R1), 0.04, Rise), true, R1, R2);
	}
	if (Top >= 0.0)
	{
		Beam(X, Top, J1 * Step - FMath::Clamp(Gap * (0.1 + 0.25 * R2), 0.045, 0.16), true, R2, R1);
	}
}

void FBrecheWallSkin::Beam(double X, double YFrom, double YTo, bool bSnapped, double R1, double R2)
{
	// One stud from YFrom (inside the wall) to YTo; a broken one is bent with a splintered end.
	const double Hd = FMath::Min(0.6 * Half, 0.045);
	const double Dir = Sign(YTo - YFrom);
	const FVector Bend = bSnapped ? FVector((R2 - 0.5) * 0.04, 0, (R1 - 0.5) * 0.05) : FVector::ZeroVector;
	const FVector2D Corners[] = {FVector2D(-StudHalf, -Hd), FVector2D(StudHalf, -Hd), FVector2D(StudHalf, Hd), FVector2D(-StudHalf, Hd)};
	const FVector SideN[] = {FVector(0, 0, -1), FVector(1, 0, 0), FVector(0, 0, 1), FVector(-1, 0, 0)};
	FVector Base[4];
	FVector Tip[4];
	for (int32 I = 0; I < 4; ++I)
	{
		const FVector2D C = Corners[I];
		Base[I] = FVector(X + C.X, YFrom, C.Y);
		const double Short = bSnapped ? 0.06 * (0.5 + 0.5 * Hash(X * 13.0 + I, YTo * 7.0 + I * 3.0)) : 0.0;
		Tip[I] = FVector(X + C.X, YTo - Dir * Short, C.Y) + Bend;
	}
	for (int32 I = 0; I < 4; ++I)
	{
		const int32 Q = (I + 1) % 4;
		Quad(Base[I], Base[Q], Tip[Q], Tip[I], SideN[I], Wood);
	}
	if (bSnapped)
	{
		const FVector Spike = FVector(X + (R1 - 0.5) * StudHalf, YTo + Dir * 0.03 * R2, (R2 - 0.5) * Hd) + Bend;
		for (int32 I = 0; I < 4; ++I)
		{
			Tri(Tip[I], Tip[(I + 1) % 4], Spike, Wood, Wood, Wood, FVector(0, Dir, 0) + SideN[I] * 0.5);
		}
	}
}

FVector2D FBrecheWallSkin::SpallDir(const FVector2D& P)
{
	// Direction from the solid into the hole at an outline point (zero against a frame, which stays flat).
	if (const FVector2D* Found = Dirs.Find(P))
	{
		return *Found;
	}
	FVector2D Dir = FVector2D::ZeroVector;
	if (!OnFrame(P))
	{
		const double E = 0.004;
		const FVector2D G(Field(P + FVector2D(E, 0)) - Field(P - FVector2D(E, 0)), Field(P + FVector2D(0, E)) - Field(P - FVector2D(0, E)));
		if (G.SizeSquared() > 0.000000000001)
		{
			Dir = -G.GetSafeNormal();
		}
	}
	Dirs.Add(P, Dir);
	return Dir;
}

bool FBrecheWallSkin::OnFrame(const FVector2D& P) const
{
	const FVector2D G(P.X / Cell.X, P.Y / Cell.Y);
	const int32 Ix = FMath::RoundToInt32(G.X);
	const int32 Iy = FMath::RoundToInt32(G.Y);
	if (FMath::Abs(G.X - Ix) < 0.0001)
	{
		const int32 Cy = FMath::Clamp(FMath::FloorToInt32(G.Y), 0, Rows - 1);
		if (State(Ix - 1, Cy) < 0 || State(Ix, Cy) < 0)
		{
			return true;
		}
	}
	if (FMath::Abs(G.Y - Iy) < 0.0001)
	{
		const int32 Cx = FMath::Clamp(FMath::FloorToInt32(G.X), 0, Cols - 1);
		if (State(Cx, Iy - 1) < 0 || State(Cx, Iy) < 0)
		{
			return true;
		}
	}
	return false;
}

void FBrecheWallSkin::Quad(const FVector& A, const FVector& B, const FVector& C, const FVector& D, const FVector& Normal, const FLinearColor& Color)
{
	Tri(A, B, C, Color, Color, Color, Normal);
	Tri(A, C, D, Color, Color, Color, Normal);
}

void FBrecheWallSkin::Tri(FVector A, FVector B, FVector C, FLinearColor CA, FLinearColor CB, FLinearColor CC, const FVector& Normal)
{
	// Godot fronts are clockwise: orient each triangle so it faces `Normal`.
	FVector FaceN = FVector::CrossProduct(C - A, B - A);
	if (FaceN.SizeSquared() < 0.00000000000001)
	{
		return;
	}
	if (FVector::DotProduct(FaceN, Normal) < 0.0)
	{
		Swap(B, C);
		Swap(CB, CC);
		FaceN = -FaceN;
	}
	FaceN.Normalize();
	Verts.Add(A);
	Verts.Add(B);
	Verts.Add(C);
	Norms.Add(FaceN);
	Norms.Add(FaceN);
	Norms.Add(FaceN);
	Colors.Add(CA);
	Colors.Add(CB);
	Colors.Add(CC);
}
