using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

/// <summary>One row of the scoreboard (Dec 2026 look, built by Tools/UI/Restyle Score Board): a chunky GUI PRO Kit row
/// tinted in the team colour, the class emblem on a dark round backing, white Lilita One texts with a dark outline and
/// drop shadow.</summary>
public class UIPlayerScoreItem : MonoBehaviour
{
    /// <summary>Row tint per team (index = Team: red, blue), multiplied on the white Btn_MainButton_White sprite.</summary>
    public static readonly Color[] RowColors = { new Color(0.93f, 0.36f, 0.33f), new Color(0.27f, 0.58f, 0.95f) };

    public Image background;
    public Image classIcon;
    [Tooltip("Same sprite as classIcon, black and offset down: the emblem's drop shadow")]
    public Image classIconShadow;
    public TMP_Text txtPlayerName;
    public TMP_Text txtKill;
    public TMP_Text txtDeath;
    public TMP_Text txtDamage;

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
        if (classIconShadow != null)
        {
            classIconShadow.sprite = icon;
            classIconShadow.preserveAspect = true;
        }
    }

    public void SetColor(Team team)
    {
        int i = team == Team.blue ? 1 : 0;
        if (background != null) background.color = RowColors[i];
        // texts stay white (dark outline + shadow in the shared material): readable on the team-coloured row
        txtPlayerName.color = Color.white;
        txtKill.color = Color.white;
        txtDeath.color = Color.white;
        txtDamage.color = Color.white;
    }
}
