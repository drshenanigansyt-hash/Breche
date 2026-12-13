#pragma once

#include "CoreMinimal.h"

/**
 * The drawn surface of a destructible panel: port of scripts/map/wall_skin.gd.
 *
 * Damage and navigation use cells. Rendering and collision share a fracture surface sampled
 * `Subdivisions` times per cell side (marching squares). Cells far from any break stay one quad per
 * face, so intact walls cost the same.
 *
 * Everything here is in the Godot panel frame, in metres: the surface spans x in [0, width],
 * y in [0, height], z in [-thickness/2, thickness/2], triangles wound as Godot draws them.
 * ABrecheWall maps it to Unreal (centimetres, Y and Z swapped, winding flipped).
 */
struct FBrecheWallSkin
{
	/** Vertex colour codes read by the wall material (wall.gdshader). */
	static const FLinearColor Rim;   // face vertex on a cut: the shader chips the paint around it
	static const FLinearColor SkinLayer;  // fracture layer just under the paint
	static const FLinearColor Core;
	static const FLinearColor Wood;

	/** Signed distance to the outline of one cut (negative inside). Shared with ABrecheWall::Cut. */
	static double CutDistance(const FVector2D& P, const FBox2D& Rect, int32 Material, double Seed);

	/**
	 * Builds the surface. Hp: one value per cell, > 0 standing, 0 broken, -1 no cell (opening).
	 * Kind: 0 wall, 1 exterior, 2 floor, 3 barricade. MetalSide: side of the reinforcement sheet (0 none).
	 * Dents: cell index -> impact point (panel frame) for the bowls left by bullets.
	 */
	void Build(const TArray<float>& InHp, int32 InCols, int32 InRows, const FVector2D& InCell, double Thickness,
		double NoiseSeed, int32 InKind, double InMetalSide, const TArray<FBox2D>& Shapes, const TSet<int32>& CutCells,
		const TMap<int32, FVector>& InDents);

	/** Triangles (3 vertices each, no index sharing). The first SolidCount vertices are the collision. */
	TArray<FVector> Verts;
	TArray<FVector> Norms;
	TArray<FLinearColor> Colors;
	int32 SolidCount = 0;

private:
	int32 Subdivisions = 4;
	TArray<float> Hp;
	int32 Cols = 1;
	int32 Rows = 1;
	FVector2D Cell = FVector2D(1.0, 1.0);
	double Half = 0.1;
	FVector2D SeedOffset = FVector2D::ZeroVector;
	double SpallScale = 1.0;
	int32 Nx = 1;
	TArray<double> Samples;
	TMap<FVector2D, FVector2D> Dirs;
	TMap<FVector2D, TArray<FVector>> Profiles;
	int32 Kind = 0;
	double MetalSide = 0.0;
	TArray<int32> Modes;
	bool bBroken = false;
	TArray<FBox2D> Cuts;
	TSet<int32> Carved;
	TMap<int32, FVector> Dents;

	double CutDistanceAll(const FVector2D& P) const;
	int32 State(int32 X, int32 Y) const;
	int32 Around(int32 X, int32 Y) const;
	double Field(const FVector2D& P) const;
	static double Value(const FVector2D& P);
	static double Hash(double X, double Y);
	FVector2D Pos(int32 I, int32 J) const;
	double Sample(int32 I, int32 J);
	FVector2D Cross(FIntPoint A, FIntPoint B);
	void Dent(const TArray<FVector2D>& C, const FVector& HitPoint);
	void FullCell(int32 X, int32 Y);
	void MixedCell(int32 X, int32 Y);
	void Run(int32 X, int32 Y, int32 A0, int32 A1, int32 B);
	bool SubSquare(int32 X, int32 Y, int32 A, int32 B);
	void Face(const TArray<FVector2D>& Pts, const TArray<uint8>& RimFlags);
	void Frame(const FVector2D& A, const FVector2D& B, FIntPoint N);
	void Cut(const FVector2D& A, const FVector2D& B);
	const TArray<FVector>& Profile(const FVector2D& P);
	TArray<FVector2D> Steps(const FVector2D& P) const;
	double Layer(const FVector2D& P, int32 L) const;
	double Brick(const FVector2D& P, int32 Row) const;
	void Flap(const FVector2D& A, const FVector2D& B, const FVector& Out);
	int32 OpenAt(double X, double Y) const;
	void Studs();
	void Stud(double X, int32 K, const TArray<int32>& Line, int32 J0, int32 J1, double Step, int32 Count);
	void Beam(double X, double YFrom, double YTo, bool bSnapped, double R1, double R2);
	FVector2D SpallDir(const FVector2D& P);
	bool OnFrame(const FVector2D& P) const;
	void Quad(const FVector& A, const FVector& B, const FVector& C, const FVector& D, const FVector& Normal, const FLinearColor& Color);
	void Tri(FVector A, FVector B, FVector C, FLinearColor CA, FLinearColor CB, FLinearColor CC, const FVector& Normal);
};
