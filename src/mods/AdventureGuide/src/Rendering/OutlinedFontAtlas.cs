using System.Reflection;
using System.Runtime.InteropServices;
using ImGuiNET;

namespace AdventureGuide.Rendering;

/// <summary>
/// Builds the guide's font atlas with a black outline drawn into every glyph.
/// Drawing the text a second time for the outline would double what each frame
/// costs. An outlined glyph is one quad like any other, because the vertex color
/// tints its white face and leaves the black outline black.
/// </summary>
internal static unsafe class OutlinedFontAtlas
{
    private const float BodySize = 15f;
    private const float BodyLine = 20f;
    private const float HeadingSize = 18f;
    private const float HeadingLine = 26f;
    private const float OutlineWidth = 1f;
    private const int OversampleX = 2;
    private const char MiddleDot = '\u00b7';
    private const char Bullet = '\u2022';

    /// <summary>Quest names in the tracker, as large as its text. Valid like <see cref="Heading"/>.</summary>
    internal static ImFontPtr Name { get; private set; }

    /// <summary>Quest names on the quest page. Valid while the guide's context is current.</summary>
    internal static ImFontPtr Heading { get; private set; }

    /// <summary>
    /// ImGui 1.88's glyph. ImGui.NET declares the three bit fields as separate
    /// integers, so its own type has the wrong size.
    /// </summary>
    [StructLayout(LayoutKind.Sequential)]
    private struct Glyph
    {
        public uint Flags;
        public float AdvanceX;
        public float X0;
        public float Y0;
        public float X1;
        public float Y1;
        public float U0;
        public float V0;
        public float U1;
        public float V1;
    }

    /// <summary>Fill the atlas of the current context and return its pixels.</summary>
    internal static byte* Build(float scale, out int width, out int height)
    {
        var atlas = ImGui.GetIO().Fonts;
        float outline = Math.Max(1f, OutlineWidth * scale);
        int radiusY = (int)Math.Ceiling(outline);
        int radiusX = radiusY * OversampleX;
        // Room for the outlines of two neighbours, so that they never touch.
        atlas.NativePtr->TexGlyphPadding = 2 * radiusX + 2;

        var builder = new ImFontGlyphRangesBuilderPtr(
            ImGuiNative.ImFontGlyphRangesBuilder_ImFontGlyphRangesBuilder()
        );
        builder.AddRanges(atlas.GetGlyphRangesDefault());
        builder.AddChar(Bullet);
        builder.BuildRanges(out ImVector ranges);
        builder.Destroy();
        try
        {
            var body = Add(atlas, "LTRenovate-Medium.otf", BodySize * scale, ranges.Data, false);
            // For letters that the game's font lacks.
            Add(atlas, "Roboto-Regular.ttf", BodySize * scale * 1.1f, ranges.Data, true);
            var name = Add(atlas, "LTRenovate-SemiBold.otf", BodySize * scale, ranges.Data, false);
            var heading = Add(
                atlas,
                "LTRenovate-SemiBold.otf",
                HeadingSize * scale,
                ranges.Data,
                false
            );
            atlas.Build();
            // The game's font has no middle dot, and Roboto's is too thin to see.
            body.AddRemapChar(MiddleDot, Bullet);
            body.AddRemapChar(Navigation.RandomWays.DecimalPoint, '.');

            atlas.GetTexDataAsRGBA32(out byte* pixels, out width, out height, out int _);
            if (pixels == null || width <= 0 || height <= 0)
                throw new InvalidOperationException(
                    "Adventure Guide font atlas built with no texture data."
                );
            var face = new byte[width * height];
            for (int i = 0; i < face.Length; i++)
                face[i] = pixels[i * 4 + 3];

            Outline(body, face, pixels, width, height, outline, radiusX, radiusY);
            Outline(name, face, pixels, width, height, outline, radiusX, radiusY);
            Outline(heading, face, pixels, width, height, outline, radiusX, radiusY);
            SetLineHeight(body, (float)Math.Round(BodyLine * scale));
            SetLineHeight(name, (float)Math.Round(BodyLine * scale));
            SetLineHeight(heading, (float)Math.Round(HeadingLine * scale));
            Name = name;
            Heading = heading;
            return pixels;
        }
        finally
        {
            // The atlas reads the ranges until Build has finished.
            ImGui.MemFree(ranges.Data);
        }
    }

    internal static void Clear() => Name = Heading = default;

    private static ImFontPtr Add(
        ImFontAtlasPtr atlas,
        string file,
        float size,
        IntPtr ranges,
        bool merge
    )
    {
        using var stream = Assembly
            .GetExecutingAssembly()
            .GetManifestResourceStream("AdventureGuide." + file)
            ?? throw new InvalidOperationException($"Adventure Guide has no font {file}.");
        var bytes = new byte[stream.Length];
        stream.Read(bytes, 0, bytes.Length);
        // The atlas takes over this memory and frees it.
        var data = ImGui.MemAlloc((uint)bytes.Length);
        Marshal.Copy(bytes, 0, data, bytes.Length);

        var config = ImGuiNative.ImFontConfig_ImFontConfig();
        config->OversampleH = OversampleX;
        config->OversampleV = 1;
        config->MergeMode = merge ? (byte)1 : (byte)0;
        var font = atlas.AddFontFromMemoryTTF(
            data,
            bytes.Length,
            size,
            (ImFontConfigPtr)config,
            ranges
        );
        ImGuiNative.ImFontConfig_destroy(config);
        return font;
    }

    /// <summary>Draw the outline around each glyph and widen its quad to hold it.</summary>
    private static void Outline(
        ImFontPtr font,
        byte[] face,
        byte* pixels,
        int width,
        int height,
        float outline,
        int radiusX,
        int radiusY
    )
    {
        // How much of a pixel's opacity reaches one at this distance.
        var reach = new float[(2 * radiusX + 1) * (2 * radiusY + 1)];
        for (int dy = -radiusY, k = 0; dy <= radiusY; dy++)
        for (int dx = -radiusX; dx <= radiusX; dx++, k++)
        {
            float x = dx / (float)OversampleX;
            float distance = (float)Math.Sqrt(x * x + dy * dy);
            reach[k] = Math.Max(0f, Math.Min(1f, outline + 0.5f - distance));
        }

        var glyphs = (Glyph*)font.NativePtr->Glyphs.Data;
        for (int g = 0; g < font.NativePtr->Glyphs.Size; g++)
        {
            ref var glyph = ref glyphs[g];
            int left = (int)Math.Round(glyph.U0 * width);
            int right = (int)Math.Round(glyph.U1 * width);
            int top = (int)Math.Round(glyph.V0 * height);
            int bottom = (int)Math.Round(glyph.V1 * height);
            if (right <= left || bottom <= top || glyph.X1 <= glyph.X0)
                continue;

            for (int y = Math.Max(0, top - radiusY); y < Math.Min(height, bottom + radiusY); y++)
            for (int x = Math.Max(0, left - radiusX); x < Math.Min(width, right + radiusX); x++)
            {
                float dark = 0f;
                for (int dy = -radiusY, k = 0; dy <= radiusY; dy++)
                for (int dx = -radiusX; dx <= radiusX; dx++, k++)
                {
                    int sx = x + dx;
                    int sy = y + dy;
                    if (sx >= left && sx < right && sy >= top && sy < bottom)
                        dark = Math.Max(dark, face[sy * width + sx] * reach[k]);
                }
                bool inside = x >= left && x < right && y >= top && y < bottom;
                float light = inside ? face[y * width + x] : 0f;
                float alpha = light + (1f - light / 255f) * dark;
                byte tone = alpha > 0f ? (byte)(255f * light / alpha + 0.5f) : (byte)0;
                byte* pixel = pixels + (y * width + x) * 4;
                pixel[0] = pixel[1] = pixel[2] = tone;
                pixel[3] = (byte)(alpha + 0.5f);
            }

            float unitX = (glyph.X1 - glyph.X0) / (right - left);
            float unitY = (glyph.Y1 - glyph.Y0) / (bottom - top);
            glyph.X0 -= radiusX * unitX;
            glyph.X1 += radiusX * unitX;
            glyph.Y0 -= radiusY * unitY;
            glyph.Y1 += radiusY * unitY;
            glyph.U0 -= radiusX / (float)width;
            glyph.U1 += radiusX / (float)width;
            glyph.V0 -= radiusY / (float)height;
            glyph.V1 += radiusY / (float)height;
        }
    }

    /// <summary>
    /// Give wrapped lines more room than the font asks for, with the letters in
    /// the middle. ImGui reads the line height from the font size.
    /// </summary>
    private static void SetLineHeight(ImFontPtr font, float line)
    {
        float shift = (float)Math.Round((line - font.NativePtr->FontSize) / 2f);
        var glyphs = (Glyph*)font.NativePtr->Glyphs.Data;
        for (int g = 0; g < font.NativePtr->Glyphs.Size; g++)
        {
            glyphs[g].Y0 += shift;
            glyphs[g].Y1 += shift;
        }
        font.NativePtr->FontSize = line;
    }
}
