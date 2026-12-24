// Included inside PracticeBotUI. The 24-unit drawings leave a clear margin on
// every side so bilinear filtering never picks up the neighbouring glyph.
namespace PracticeMarkArt
{
    constexpr int32 Grid = 4;
    constexpr int32 Cell = 64;
    constexpr int32 Side = Grid * Cell;

    bool Ink(int32 Index, float X, float Y)
    {
        const auto Disk = [&](float CX, float CY, float R)
        {
            return FMath::Square(X - CX) + FMath::Square(Y - CY) <= R * R;
        };
        const auto Ring = [&](float CX, float CY, float Inner, float Outer)
        {
            return Disk(CX,CY,Outer) && !Disk(CX,CY,Inner);
        };
        const auto Stroke = [&](float AX, float AY, float BX, float BY, float Radius)
        {
            const float DX = BX - AX, DY = BY - AY;
            const float T = FMath::Clamp(((X-AX)*DX + (Y-AY)*DY) / (DX*DX + DY*DY), 0.f, 1.f);
            return Disk(AX + T*DX, AY + T*DY, Radius);
        };
        const auto Box = [&](float L, float T, float R, float B, float Radius)
        {
            return Disk(FMath::Clamp(X,L+Radius,R-Radius), FMath::Clamp(Y,T+Radius,B-Radius), Radius);
        };
        switch (Index)
        {
            case 0: // Player
                return Disk(12,7.1f,4.6f) ||
                    (Y >= 13.5f && Y <= 21.f && FMath::Square((X-12.f)/9.f) + FMath::Square((Y-21.f)/7.5f) <= 1.f);
            case 1: // Bot
                return Disk(12,4,1.9f) || Stroke(12,4,12,8,1.1f) ||
                    Box(1.8f,11,6,16.5f,1.4f) || Box(18,11,22.2f,16.5f,1.4f) ||
                    (Box(4,7,20,20.5f,3.8f) && !Box(6.2f,10,17.8f,16.8f,2.9f)) ||
                    Stroke(9.4f,12.8f,9.4f,14,1.1f) || Stroke(14.6f,12.8f,14.6f,14,1.1f);
            case 2: // Start
                return (X >= 6.f && FMath::Abs(Y-12.f) <= (21.4f-X)*.59f) ||
                    Stroke(6.5f,3.8f,6.5f,20.2f,.95f) || Disk(20,12,.98f);
            case 3: // Retry
                return (Ring(12.8f,12,6.2f,9.25f) && (X > 8.4f || Y < 11.5f)) ||
                    (X >= 1.9f && Y <= 12.1f && X+Y >= 7.3f && X+Y <= 21.9f && Y-X >= 2.5f) ||
                    Disk(8.5f,18.45f,1.5f);
            case 4: // Find a match
                return Ring(10.2f,10.2f,4.95f,8.05f) || Stroke(15.4f,15.4f,20.3f,20.3f,1.9f);
            case 5: // Friends
                return Disk(9,8.3f,4.f) || (Y <= 20.f && Disk(9,21,7.35f)) ||
                    (Disk(16.2f,7.9f,3.65f) && !Disk(9,8.3f,5.8f)) ||
                    (Disk(16.1f,19.7f,6.1f) && Y <= 20.f && !Disk(9,21,9.1f));
            case 6: // Cooldowns
                return Ring(12,13.7f,5.8f,8.5f) || Stroke(9.8f,3,14.2f,3,1.15f) ||
                    Stroke(12,3,12,6,1.2f) || Stroke(18,8.1f,19.6f,6.5f,1.2f) ||
                    Disk(12,13.7f,1.65f) || Stroke(12,13.7f,14.5f,10.7f,1.15f);
            case 7: // Energy
                return (Y >= 2.5f && Y <= 13.7f && X >= 13.1f-.77f*Y && X <= 18.8f-.56f*Y) ||
                    (Y >= 9.8f && Y <= 22.f && X >= 14.7f-.31f*Y && X <= 30.f-Y);
            case 8: // Core
                return Ring(15.1f,9.4f,4.45f,7.15f) || Disk(15.1f,9.4f,2.55f) ||
                    Stroke(2.9f,16.6f,6.5f,13.f,1.2f) || Stroke(4.9f,20.9f,9.3f,16.5f,1.28f);
            case 9: // Dock left
                return Stroke(3.6f,4,3.6f,20,1.45f) || Stroke(8.2f,12,20,12,1.53f) ||
                    Stroke(8.2f,12,14.2f,6,1.53f) || Stroke(8.2f,12,14.2f,18,1.53f);
            case 10: // Dock right
                return Ink(9,24.f-X,Y);
            case 11: // Close
                return Stroke(5,5,19,19,1.7f) || Stroke(5,19,19,5,1.7f);
            case 12: // Arena
                return (Box(1.6f,4.2f,22.4f,19.8f,4.5f) && !Box(4,6.6f,20,17.4f,2.1f)) ||
                    Ring(12,12,1.6f,3.65f) || (FMath::Abs(X-12) < 1.1f && Y >= 6 && Y <= 18 && !Disk(12,12,2)) ||
                    Box(3,9.2f,5.8f,14.8f,1) || Box(18.2f,9.2f,21,14.8f,1);
            case 13: // Next
                return Stroke(9,5,16,12,1.74f) || Stroke(9,19,16,12,1.74f);
            case 14: // Down
                return Ink(13,Y,X);
            case 15: // Expand
                return Stroke(20,4,20,10,1.4f) || Stroke(20,4,14,4,1.4f) || Stroke(20,4,14.1f,9.9f,1.4f) ||
                    Stroke(4,20,4,14,1.4f) || Stroke(4,20,10,20,1.4f) || Stroke(4,20,9.9f,14.1f,1.4f);
            default:
                return false;
        }
    }

    TArray64<uint8> Rasterize()
    {
        // White RGB in the clear pixels avoids a dark fringe when Slate tints
        // and scales the straight-alpha image. Only the BGRA alpha byte varies.
        constexpr int32 Samples = 4;
        constexpr int32 Area = Samples * Samples;
        TArray64<uint8> Pixels;
        Pixels.Init(255, Side * Side * 4);
        for (int32 Y = 0; Y < Side; ++Y)
        {
            for (int32 X = 0; X < Side; ++X)
            {
                const int32 Index = (Y / Cell) * Grid + X / Cell;
                int32 Coverage = 0;
                for (int32 J = 0; J < Samples; ++J)
                for (int32 I = 0; I < Samples; ++I)
                {
                    const float U = ((X % Cell) + (I+.5f)/Samples) * (24.f / Cell);
                    const float V = ((Y % Cell) + (J+.5f)/Samples) * (24.f / Cell);
                    Coverage += Ink(Index,U,V) ? 1 : 0;
                }
                Pixels[(Y*Side + X)*4 + 3] = static_cast<uint8>((255*Coverage + Area/2) / Area);
            }
        }
        return Pixels;
    }
}

UTexture2D* PracticeMarks(FString& Errors)
{
    using namespace PracticeMarkArt;
    const TCHAR* AssetName = TEXT("T_PracticeMarks");
    const FString PackageName = FString(Root) + AssetName;
    const FString MarksPath = PackageName + TEXT(".") + AssetName;
    const FString Filename = FPackageName::LongPackageNameToFilename(PackageName, FPackageName::GetAssetPackageExtension());
    auto Fail = [&](const TCHAR* Reason) -> UTexture2D*
    {
        Errors += FString(Reason) + TEXT(" ") + MarksPath + TEXT(". ");
        return nullptr;
    };
    const bool OnDisk = FPackageName::DoesPackageExist(PackageName);
    UTexture2D* Atlas = FindObject<UTexture2D>(nullptr, *MarksPath);
    if (!Atlas && OnDisk) Atlas = LoadObject<UTexture2D>(nullptr, *MarksPath);
    if (!Atlas && (OnDisk || FindObject<UObject>(nullptr, *MarksPath)))
        return Fail(TEXT("Cannot load existing Practice texture"));

    const auto Pixels = Rasterize();
    const bool NewAsset = !Atlas;
    if (NewAsset)
    {
        auto* Package = CreatePackage(*PackageName);
        if (!Package) return Fail(TEXT("Cannot create Practice texture package"));
        Atlas = NewObject<UTexture2D>(Package, AssetName, RF_Public | RF_Standalone | RF_Transactional);
        if (!Atlas) return Fail(TEXT("Cannot create Practice texture"));
    }
    else
    {
        if (Atlas->GetPathName() != MarksPath || Atlas->GetOutermost()->IsDirty())
            return Fail(TEXT("Preserving redirected or edited Practice texture"));
        TArray64<uint8> Previous;
        if (OnDisk && Atlas->Source.IsValid() && Atlas->Source.GetSizeX() == Side && Atlas->Source.GetSizeY() == Side &&
            Atlas->Source.GetNumMips() == 1 && Atlas->Source.GetFormat() == TSF_BGRA8 &&
            Atlas->CompressionSettings == TC_EditorIcon && Atlas->LODGroup == TEXTUREGROUP_UI &&
            Atlas->MipGenSettings == TMGS_NoMipmaps && Atlas->Filter == TF_Bilinear &&
            Atlas->AddressX == TA_Clamp && Atlas->AddressY == TA_Clamp && Atlas->SRGB &&
            Atlas->NeverStream && !Atlas->VirtualTextureStreaming &&
            Atlas->Source.GetMipData(Previous, 0) && Previous == Pixels)
            return Atlas;
        Atlas->PreEditChange(nullptr);
    }

    Atlas->Source.Init(Side, Side, 1, 1, TSF_BGRA8, Pixels.GetData());
    Atlas->CompressionSettings = TC_EditorIcon;
    Atlas->LODGroup = TEXTUREGROUP_UI;
    Atlas->MipGenSettings = TMGS_NoMipmaps;
    Atlas->NeverStream = true;
    Atlas->VirtualTextureStreaming = false;
    Atlas->Filter = TF_Bilinear;
    Atlas->AddressX = TA_Clamp;
    Atlas->AddressY = TA_Clamp;
    Atlas->SRGB = true;
    if (NewAsset) FAssetRegistryModule::AssetCreated(Atlas);
    Atlas->PostEditChange();
    auto* Package = Atlas->GetOutermost();
    Package->MarkPackageDirty();
    FSavePackageArgs SaveArgs;
    SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
    if (!UPackage::SavePackage(Package, Atlas, *Filename, SaveArgs) || !FPaths::FileExists(Filename))
        return Fail(TEXT("Cannot save Practice texture"));
    return Atlas;
}

FSlateBrush PracticeMarkBrush(UTexture2D* Atlas, int32 Index, float Size, FLinearColor Tint)
{
    FSlateBrush Brush;
    if (!IsValid(Atlas) || Index < 0 || Index >= PracticeMarkArt::Grid * PracticeMarkArt::Grid || Size <= 0.f)
    {
        Brush.DrawAs = ESlateBrushDrawType::NoDrawType;
        return Brush;
    }
    constexpr float Span = 1.f / PracticeMarkArt::Grid;
    const FVector2f UV((Index % PracticeMarkArt::Grid) * Span, (Index / PracticeMarkArt::Grid) * Span);
    Brush.SetResourceObject(Atlas);
    Brush.SetImageSize(FVector2D(Size,Size));
    Brush.SetUVRegion(FBox2f(UV, UV + FVector2f(Span,Span)));
    Brush.DrawAs = ESlateBrushDrawType::Image;
    Brush.ImageType = ESlateBrushImageType::FullColor;
    Brush.TintColor = FSlateColor(Tint);
    return Brush;
}
