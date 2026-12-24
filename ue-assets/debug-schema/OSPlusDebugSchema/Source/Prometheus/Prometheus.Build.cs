using UnrealBuildTool;

// Authoring schema only. Never build or install this module as game runtime code.
public class Prometheus : ModuleRules
{
    public Prometheus(ReadOnlyTargetRules Target) : base(Target)
    {
        if (Target.Type != TargetType.Editor)
        {
            throw new BuildException("OSPlusDebugSchema's Prometheus module is editor-only.");
        }

        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        bUseUnity = false;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "Niagara", "UMG",
            "GameplayAbilities", "GameplayTags", "OdyUI" });
    }
}
