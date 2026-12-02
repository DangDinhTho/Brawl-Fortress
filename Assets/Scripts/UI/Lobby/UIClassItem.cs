using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;

public class UIClassItem : MonoBehaviour
{
    public TF2Class tF2Class;
    public PopupSelectClass popupSelectClass;
    public TMP_Text txtPlayCount;
    // the card's class name: shown from Main.csv (key = class id), the prefab text is only a placeholder
    public TMP_Text txtName;

    private void OnEnable()
    {
        if (txtName != null) txtName.text = LocalizationManager.Localize(tF2Class.ToString());
        txtPlayCount.text = PlayerPrefs.GetInt($"ClassPlayCount_{tF2Class}", 0).ToString();
    }

    public void OnSelectClick()
    {
        HomeManager.instance.SetCharacterClass(tF2Class);
        popupSelectClass.OnSelectClass(tF2Class);
        //HomeManager.instance.audioSource.PlayOneShot(effectSound);
    }
}
