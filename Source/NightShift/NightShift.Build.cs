using UnrealBuildTool;

public class NightShift : ModuleRules
{
	public NightShift(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "UMG", "Slate", "SlateCore", "ProceduralMeshComponent", "Json", "RenderCore", "NavigationSystem"
		});
	}
}
