using UnrealBuildTool;

public class OSPlusDebugAuthoring : ModuleRules
{
    public OSPlusDebugAuthoring(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
        PrivateDependencyModuleNames.AddRange(new[] {
            "Prometheus", "OdyUI", "Niagara", "UMG", "UMGEditor", "Slate", "SlateCore", "InputCore", "GameplayTags", "UnrealEd", "BlueprintGraph", "Kismet", "KismetCompiler", "AssetRegistry", "AssetTools"
        });
    }
}
