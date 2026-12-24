using UnrealBuildTool;
public class OdyUI : ModuleRules {
 public OdyUI(ReadOnlyTargetRules Target) : base(Target) {
  if (Target.Type != TargetType.Editor) throw new BuildException("OdyUI schema is authoring-only.");
  PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
  PublicDependencyModuleNames.AddRange(new[] {"Core","CoreUObject","Engine"});
 }
}
