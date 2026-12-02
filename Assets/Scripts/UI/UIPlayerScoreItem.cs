using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class UIPlayerScoreItem : MonoBehaviour
{
    public Image classIcon;
    public Text txtPlayerName;
    public Text txtKill;
    public Text txtDeath;
    public Text txtDamage;

    public void SetData(CharacterScore score)
    {
        txtPlayerName.text = score.playerName;
        txtKill.text = score.kills.ToString();
        txtDeath.text = score.deaths.ToString();
        txtDamage.text = score.damages.ToString();
        // Team emblem (Assets/GUIComplete/class_icons/class_emblem_<class>_<red|blue>, Dec 2026); old white icon as fallback
        Team team = score.team == Team.blue ? Team.blue : Team.red;
        Sprite icon = GUIManager.instan.GetClassIcon($"class_emblem_{score.classId}_{team}");
        if (icon == null) icon = GUIManager.instan.GetClassIcon($"leaderboard_class_{score.classId}");
        classIcon.sprite = icon;
        classIcon.color = Color.white;
        classIcon.preserveAspect = true;
    }

    public void SetColor(Team team)
    {
        Color teamColor = GUIManager.instan.teamColor[(int)team];
        txtPlayerName.color = teamColor;
        txtKill.color = teamColor;
        txtDeath.color = teamColor;
        txtDamage.color = teamColor;
    }
}
