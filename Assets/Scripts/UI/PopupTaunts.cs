using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class PopupTaunts : PopupBase
{
    //public GameObject tauntItemPref;
    public Transform tauntsContainer;
    private List<UserItem> allTaunt;

    public override void OnCreate(params object[] args)
    {
        //tauntItemPref.SetActive(false);
        base.OnCreate(args);

        // Rebuilt on every open (cheap, pooled items): the class may have changed since last time, and the
        // taunts the current class can play are listed first, the greyed ones (other classes) after them.
        int i = 0;
        allTaunt = GameManager.instan.userData.GetUserTaunts();
        if (allTaunt != null && allTaunt.Count > 0)
        {
            var player = ArenaManager.Instance != null ? ArenaManager.Instance.mainPlayer : null;
            var sorted = new List<UserItem>(allTaunt.Count);
            var greyed = new List<UserItem>();
            foreach (var t in allTaunt)
            {
                bool usable = player == null
                    || UITauntItemButton.CanUse(t.itemId, ConfigManager.GetTauntFromItemId(t.itemId), player.tF2Class);
                (usable ? sorted : greyed).Add(t);
            }
            sorted.AddRange(greyed);   // stable: each group keeps the inventory order

            for (; i < sorted.Count; i++)
            {
                var item = GUIManager.instan.CreateListItem<UITauntItemButton>(tauntsContainer, i);
                item.Init(sorted[i], this);
            }
        }
        GUIManager.instan.CleanListItem(tauntsContainer, i);
    }

    //private Taunt[] CheatAllTaunt(TF2Class mainPlayerClass)
    //{
    //    List<Taunt> taunts = new List<Taunt>();
    //    for (Taunt taunt = Taunt.None; taunt < Taunt.Max; taunt++)
    //    {
    //        if (taunt.ToString().StartsWith(mainPlayerClass.ToString()))
    //        {
    //            taunts.Add(taunt);
    //        }
    //    }

    //    return taunts.ToArray();
    //}
}
