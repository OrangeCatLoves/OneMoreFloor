using System;
using System.IO;
using UnityEditor;

namespace OneMoreFloor.EditorTools
{
    /// <summary>
    /// Import settings for the player characters' models (Blender's tools/blender/mannequins): every FBX under
    /// <see cref="Folder"/>. Bodies (SK_Mannequin_*) become Humanoids, so any Humanoid animation plays on them;
    /// Unity maps the bones by their names, which are Unity's own Humanoid names. Gear and pets keep their
    /// skeleton as plain transforms (the character builder re-binds gear to the body's bones by name).
    /// Materials aren't imported: the URP materials are made and assigned by the character setup.
    /// </summary>
    public sealed class CharacterImportRules : AssetPostprocessor
    {
        public const string Folder = "Assets/_OneMoreFloor/Art/Shared/Characters/";

        public static bool IsBody(string path) => Path.GetFileName(path).StartsWith("SK_Mannequin_", StringComparison.Ordinal);

        /// <summary>
        /// Swatch textures (names containing "Swatch": a few flat colour blocks that faces point their UVs at) stay
        /// sharp and unblended: no filtering, no mipmaps, no compression. Other character textures keep defaults.
        /// </summary>
        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(Folder, StringComparison.Ordinal))
                return;
            var importer = (TextureImporter)assetImporter;
            if (Path.GetFileName(assetPath).StartsWith("T_Mannequin_Stubble_", StringComparison.Ordinal))
            {
                importer.sRGBTexture = false;                     // a mask (in the alpha), not a colour
                return;
            }
            if (!Path.GetFileName(assetPath).Contains("Swatch"))
                return;
            importer.filterMode = UnityEngine.FilterMode.Point;
            importer.mipmapEnabled = false;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.wrapMode = UnityEngine.TextureWrapMode.Clamp;
        }

        private void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(Folder, StringComparison.Ordinal) ||
                !assetPath.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                return;
            var importer = (ModelImporter)assetImporter;
            // Metres in, metres out, upright and facing +Z. The files are already Y-up (tools/blender/export_unity.py
            // export_character): baking an axis change would build the Humanoid avatar lying down.
            importer.globalScale = 1f;
            importer.useFileScale = true;
            importer.bakeAxisConversion = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.importVisibility = false;
            // Readable meshes: the character builder copies them to fit gear, and the fit checker reads them.
            importer.isReadable = true;
            importer.meshCompression = ModelImporterMeshCompression.Off;
            importer.importNormals = ModelImporterNormals.Import;
            importer.importBlendShapes = true;
            importer.importBlendShapeNormals = ModelImporterNormals.Calculate;
            importer.materialImportMode = ModelImporterMaterialImportMode.None;
            importer.optimizeGameObjects = false;
            importer.importAnimation = false;
            if (IsBody(assetPath))
            {
                importer.animationType = ModelImporterAnimationType.Human;
                importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                // Map the avatar afresh on every import, as on a first import. Unity otherwise keeps the bone map and
                // rest pose stored in the .meta from the first import, and a re-exported skeleton then animates
                // wrongly (seen 11 Dec 2026: bodies turned round, shoulders torn).
                var description = importer.humanDescription;
                description.human = Array.Empty<UnityEngine.HumanBone>();
                description.skeleton = Array.Empty<UnityEngine.SkeletonBone>();
                importer.humanDescription = description;
            }
            else
            {
                importer.animationType = ModelImporterAnimationType.Generic;
                importer.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
            }
        }
    }
}
