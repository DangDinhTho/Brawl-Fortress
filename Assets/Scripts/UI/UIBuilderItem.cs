using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class UIBuilderItem : MonoBehaviour
{
    [HideInInspector]
    public BuildableEntry entry;
    public BuildableType buildableType;
    //public Transform direcUI;
    public PopupEngineerBuilder popupEngineerBuilder;
    public Text txtStatus;
    public GameObject buildedObj;
    
    
    
    public void InitData(BuildableEntry _buildableEntry)
    {
        this.entry = _buildableEntry;
        txtStatus.text = "BUILT";
        txtStatus.color = new Color(0.45f, 1f, 0.3f);
        buildedObj.SetActive(true);
        RefreshAffordable();
    }

    public void InitEmpty()
    {
        this.entry = null;
        txtStatus.text = "BUILD";
        txtStatus.color = new Color(1f, 0.85f, 0.25f);
        buildedObj.SetActive(false);
        RefreshAffordable();
    }

    /// <summary>Grayscale icon when this building is not built yet and the Engineer lacks the metal for it.</summary>
    void RefreshAffordable()
    {
        bool built = entry != null && !entry.health.death;
        bool gray = !built && popupEngineerBuilder != null && !popupEngineerBuilder.CanAfford(buildableType);
        // The whole card (Card_UIBuilderItem: blue frame + name) turns gray, not just the icon: the teleporter
        // icons are gray already, a gray icon alone did not show
        var cardRoot = transform.parent != null && transform.parent.name.StartsWith("Card_") ? transform.parent.gameObject : gameObject;
        var group = UIGrayscaleGroup.Of(cardRoot);
        if (group.IsGray != gray || !initedGray) group.SetGray(gray);
        initedGray = true;
    }
    bool initedGray;

    // Metal changes while the popup is open (ammo packs, dispenser): follow it
    private void Update()
    {
        RefreshAffordable();
    }

    public void OnSelectClick()
    {
        if(entry != null && !entry.health.death) return;
        popupEngineerBuilder.SelectBuildableType(this.buildableType);
    }
}
