using System;
using System.Collections;
using System.Collections.Generic;
using Photon.Pun;
using UnityEngine;

public class PopupEngineerBuilder : PopupBase
{
    public UIBuilderItem[] allUIBuilderItems;
    private Dictionary<BuildableType, UIBuilderItem> uiBuilderItems = new Dictionary<BuildableType, UIBuilderItem>();
    private TF2Player mainPlayer;
    public GameObject selectionBuildablePanel;
    public GameObject buildPanel;
    public GameObject movePanel;
    [HideInInspector]
    public bool isMoveBuildable;
    private EngineerBlueprint engineerBlueprint;
    private WeaponType previousWeapon = WeaponType.Primary;
    private UIEngineerHUD uiEngineerHUD;
    private BuildableEntry moveEntry;
    private Wrench wrench;

    //private void Awake()
    //{
       
    //}

    public void Init()
    {
        for (int i = 0; i < allUIBuilderItems.Length; i++)
        {
            uiBuilderItems.Add(allUIBuilderItems[i].buildableType, allUIBuilderItems[i]);
        }
    }

    private void Start()
    {
       // Init

    }

    public override void OnCreate(params object[] args)
    {
        base.OnCreate(args);

        if (uiBuilderItems.Count == 0) Init();

        mainPlayer = ArenaManager.Instance.mainPlayer;
        engineerBlueprint = mainPlayer.remotePlayer.GetComponentInChildren<EngineerBlueprint>();
        uiEngineerHUD = UIMainHud.instan.GetHUD<UIEngineerHUD>();

        wrench = (Wrench)mainPlayer.FPSPlayer.weaponSlots[WeaponType.Mele];
        EnsureMetalCounter();
        shownMetal = int.MinValue;

        if (args.Length > 0)
        {
            moveEntry = (BuildableEntry)args[0];
            isMoveBuildable = true;
        }
        else
        {
            isMoveBuildable = false;
        }

        if (isMoveBuildable)
        {
            SwitchMovePanel();
        }
        else
        {
            SwitchSelectBuildableTypePanel();
        }

        for(BuildableType buildableType = BuildableType.Sentry; buildableType <= BuildableType.TeleporterExit; buildableType++)
        {
            if(uiEngineerHUD.uiBuildableHUDItems[buildableType].buildableEntry != null && !uiEngineerHUD.uiBuildableHUDItems[buildableType].buildableEntry.health.death)
            {
                uiBuilderItems[buildableType].InitData(uiEngineerHUD.uiBuildableHUDItems[buildableType].buildableEntry);
            }
            else
            {
                uiBuilderItems[buildableType].InitEmpty();
            }
        }
        
        mainPlayer.healthManager.OnDeath += OnPlayerDie;
        mainPlayer.FPSPlayer.OnSwitchWeapon += OnWeaponSwitched;
    }

    public override void OnDismiss()
    {
        base.OnDismiss();
        mainPlayer.healthManager.OnDeath -= OnPlayerDie;
        mainPlayer.FPSPlayer.OnSwitchWeapon -= OnWeaponSwitched;
        if (!mainPlayer.healthManager.death)
            mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.Mele);
    }

    public void OnWeaponSwitched(Weapon weapon)
    {
        if (!gameObject.activeInHierarchy) return;
        if (selectionBuildablePanel.gameObject.activeInHierarchy && mainPlayer.FPSPlayer.weaponType != WeaponType.PDA)
        {
            Dismiss();
            return;
        }
        if (buildPanel.gameObject.activeInHierarchy && mainPlayer.FPSPlayer.weaponType != WeaponType.Building)
        {
            engineerBlueprint.Cancel();
            Dismiss();
            return;
        }
        if (movePanel.gameObject.activeInHierarchy && mainPlayer.FPSPlayer.weaponType != WeaponType.Building)
        {
            if (moveEntry == null)
            {
                mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.Building);
                return;
            }
            PosRot posRot = engineerBlueprint.Drop(moveEntry.buildableType);
            if (posRot == null)
            {
                mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.Building);
                return;
            }
            Drop();
        }
    }

    /// <summary>Metal the building costs (Blueprint.expRequired).</summary>
    public int MetalCost(BuildableType type)
    {
        if (engineerBlueprint == null || !engineerBlueprint.blueprints.ContainsKey(type)) return 0;
        return engineerBlueprint.blueprints[type].expRequired;
    }

    /// <summary>Metal the Engineer has now (Wrench.exp).</summary>
    public int Metal => wrench != null ? wrench.exp : 0;

    public bool CanAfford(BuildableType type) => Metal >= MetalCost(type);

    // Metal counter in the purple corner at the top left of the selection board, no backing; made at runtime
    [Header("Metal counter")]
    public Vector2 metalCounterPos = new Vector2(-315f, 165f);
    public Vector2 metalCounterSize = new Vector2(130f, 50f);
    UnityEngine.UI.Text txtMetal;
    int shownMetal = int.MinValue;

    public void EnsureMetalCounter()
    {
        if (txtMetal != null || selectionBuildablePanel == null) return;
        var back = BrawlHudKit.Box("MetalCounter", selectionBuildablePanel.transform, 14, Color.clear);
        var r = back.rectTransform;
        r.anchoredPosition = metalCounterPos;
        r.sizeDelta = metalCounterSize;
        var hl = back.gameObject.AddComponent<UnityEngine.UI.HorizontalLayoutGroup>();
        hl.childAlignment = TextAnchor.MiddleCenter; hl.spacing = 6f;
        hl.padding = new RectOffset(0, 0, 0, 0);
        hl.childControlWidth = hl.childControlHeight = true;
        hl.childForceExpandWidth = hl.childForceExpandHeight = false;
        Sprite icon = null; Font font = null;
        foreach (var it in allUIBuilderItems)
        {
            if (icon == null) icon = it.metalIcon;
            if (font == null && it.txtStatus != null) font = it.txtStatus.font;
        }
        if (icon != null)
        {
            var ic = BrawlHudKit.Rect("Metal", r).gameObject.AddComponent<UnityEngine.UI.Image>();
            ic.sprite = icon; ic.preserveAspect = true; ic.raycastTarget = false;
            var le = ic.gameObject.AddComponent<UnityEngine.UI.LayoutElement>();
            le.preferredWidth = le.preferredHeight = 36f;
        }
        txtMetal = BrawlHudKit.Rect("Value", r).gameObject.AddComponent<UnityEngine.UI.Text>();
        txtMetal.font = font; txtMetal.fontSize = 30; txtMetal.color = Color.white;
        txtMetal.alignment = TextAnchor.MiddleLeft; txtMetal.raycastTarget = false;
        txtMetal.horizontalOverflow = HorizontalWrapMode.Overflow;
        var ol = txtMetal.gameObject.AddComponent<UnityEngine.UI.Outline>();
        ol.effectColor = BrawlHudKit.OutlineColor; ol.effectDistance = new Vector2(2f, -2f);
    }

    void Update()
    {
        if (txtMetal == null) return;
        int m = Metal;
        if (m != shownMetal) { shownMetal = m; txtMetal.text = m.ToString(); }
    }

    public void SelectBuildableType(BuildableType type)
    {
        if (!CanAfford(type))
        {
            var font = uiBuilderItems.TryGetValue(type, out var ui) && ui.txtStatus != null ? ui.txtStatus.font : null;
            Toast.Show(string.Format(LocalizationManager.Localize("build_not_enough_metal"),
                Metal, MetalCost(type)), font);
            return;
        }

        if (mainPlayer.FPSPlayer.weaponType != WeaponType.Building && mainPlayer.FPSPlayer.weaponType != WeaponType.PDA)
        {
            previousWeapon = mainPlayer.FPSPlayer.weaponType;
        }
        
        engineerBlueprint.SelectBuild(type);
        SwitchBuildPanel();
    }

    public void Build()
    {
        if (isMoveBuildable) return;
        var entry = engineerBlueprint.Build();
        if (entry == null) return; // blueprint on an invalid spot (red): stay in build mode
        uiEngineerHUD.uiBuildableHUDItems[entry.buildableType].SetBuildable(entry);
        wrench.UseExp(engineerBlueprint.blueprints[entry.buildableType].expRequired);
        Dismiss();
    }

    public void CancelBuild()
    {
        if (engineerBlueprint.currBuildable != BuildableType.None)
        {
            engineerBlueprint.Cancel();
            SwitchSelectBuildableTypePanel();
        }
    }

    public void Drop()
    {
        if (moveEntry == null) return;
        PosRot posRot = engineerBlueprint.Drop(moveEntry.buildableType);
        if (posRot == null) return;
        
        moveEntry.OnDrop(posRot.positon, posRot.rotation);
        moveEntry = null;
        Dismiss();
        mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.Mele);
    }



    private void SwitchSelectBuildableTypePanel()
    {
        selectionBuildablePanel.gameObject.SetActive(true);
        buildPanel.SetActive(false);
        movePanel.SetActive(false);
        mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.PDA);
    }
    
    private void SwitchBuildPanel()
    {
        selectionBuildablePanel.gameObject.SetActive(false);
        buildPanel.SetActive(true);
        movePanel.SetActive(false);
        mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.Building);
    }
    
    private void SwitchMovePanel()
    {
        selectionBuildablePanel.gameObject.SetActive(false);
        buildPanel.SetActive(false);
        movePanel.SetActive(true);
        mainPlayer.FPSPlayer.SwitchWeapon(WeaponType.Building);
        engineerBlueprint.SelectMove(moveEntry.buildableType);
    }
    
    

    private void OnPlayerDie()
    {
        engineerBlueprint.Cancel();
        if (moveEntry != null)
        {
            engineerBlueprint.DiedOnMoving(moveEntry.buildableType);
            PhotonNetwork.Destroy(moveEntry.gameObject);
        }
        Dismiss();
    }
}
