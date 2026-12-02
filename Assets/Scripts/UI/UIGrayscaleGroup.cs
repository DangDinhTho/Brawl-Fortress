using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Turns every Image under this object grayscale (shader BrawlFortress/UIGrayscale, Resources/UI/UIGrayscale) and back.
/// Texts keep their colour (readable). Used for things that cannot be used right now: a taunt of another class,
/// a building the Engineer has not enough metal for. Get it with UIGrayscaleGroup.Of(gameObject).
/// </summary>
public class UIGrayscaleGroup : MonoBehaviour
{
    const string ShaderName = "BrawlFortress/UIGrayscale";
    static Material grayMaterial;

    // Not serialized: a clone (GUIManager.CreateListItem instantiates child 0) builds its own cache
    Image[] images;
    Material[] baseMaterials;
    bool gray;

    public bool IsGray => gray;

    /// <summary>Shared grayscale UI material. Null if the shader is missing.</summary>
    public static Material GrayMaterial
    {
        get
        {
            if (grayMaterial == null)
            {
                var shader = Resources.Load<Shader>("UI/UIGrayscale");
                if (shader != null) grayMaterial = new Material(shader) { name = "UIGrayscale" };
            }
            return grayMaterial;
        }
    }

    public static UIGrayscaleGroup Of(GameObject go)
    {
        var g = go.GetComponent<UIGrayscaleGroup>();
        return g != null ? g : go.AddComponent<UIGrayscaleGroup>();
    }

    void Cache()
    {
        if (images != null) return;
        images = GetComponentsInChildren<Image>(true);
        baseMaterials = new Material[images.Length];
        for (int i = 0; i < images.Length; i++)
        {
            // m_Material only (null = default UI material). A clone of a grayed object comes with the gray material
            // already set: it must not be remembered as its own.
            var m = images[i].material;
            bool isGray = m != null && m.shader != null && m.shader.name == ShaderName;
            baseMaterials[i] = m == images[i].defaultMaterial || isGray ? null : m;
        }
    }

    public void SetGray(bool value)
    {
        Cache();
        gray = value;
        var mat = GrayMaterial;
        for (int i = 0; i < images.Length; i++)
        {
            if (images[i] == null) continue;
            images[i].material = value && mat != null ? mat : baseMaterials[i];
        }
    }
}
