using UnrealBuildTool;

public class Breche : ModuleRules
{
	public Breche(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicIncludePaths.Add(ModuleDirectory);
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "AIModule", "NavigationSystem",
			"Niagara", "PhysicsCore", "DeveloperSettings", "UMG", "Slate", "SlateCore", "AssetRegistry", "ProceduralMeshComponent"
		});
	}
}
