using System;
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class UIPackItem : MonoBehaviour
{
    public Transform itemContainer;
    public TMP_Text txtPackName;
    public Text txtTimeRemaining;
    public TMP_Text txtPrice;
    private ItemConfig packConfig;
    private Coroutine countdown;

    public void SetData(ItemConfig packConfig)
    {
        this.packConfig = packConfig;
        var packData = packConfig.itemProperties?.packData;

        // Item is reused by CreateListItem: stop the countdown of the previous pack.
        if (countdown != null)
        {
            StopCoroutine(countdown);
            countdown = null;
        }

        if (packData == null || (packData.expirationDate > 0 && packData.expirationDate <= DateTimeOffset.UtcNow.ToUnixTimeSeconds()))
        {
            gameObject.SetActive(false);
            return;
        }

        txtPackName.text = packConfig.catalogItem.DisplayName;
        txtPrice.text = GetPriceText();

        int index = 0;
        if (packData.currncies != null)
            foreach (var currency in packData.currncies)
            {
                var elementItem = GUIManager.instan.CreateListItem<UIPackElementItem>(itemContainer, index);
                elementItem.SetCurrencyData(currency);
                index++;
            }

        if (packData.itemDatas != null)
            foreach (var itemData in packData.itemDatas)
            {
                var elementItem = GUIManager.instan.CreateListItem<UIPackElementItem>(itemContainer, index);
                elementItem.SetItemData(itemData);
                index++;
            }

        GUIManager.instan.CleanListItem(itemContainer, index);

        // event pack: counts down to the end of its event (EventPack)
        var ev = EventPack.EventOf(packConfig.itemId);
        long expiration = ev != null ? ev.end.ToUnixTimeSeconds() : packData.expirationDate;
        if (expiration > 0)
        {
            txtTimeRemaining.gameObject.SetActive(true);
            countdown = StartCoroutine(CountTime(expiration));
        }
        else
        {
            txtTimeRemaining.gameObject.SetActive(false);
        }
    }

    private string GetPriceText() => PriceText(packConfig);

    /// <summary>Store price in the player's currency; falls back to the PlayFab "RM" price (cents, USD).</summary>
    public static string PriceText(ItemConfig packConfig)
    {
        string local = IAPManager.instan != null ? IAPManager.instan.GetLocalizedPrice(packConfig.itemId.ToString()) : null;
        if (!string.IsNullOrEmpty(local)) return local;

        var prices = packConfig.catalogItem.VirtualCurrencyPrices;
        if (prices != null && prices.TryGetValue("RM", out var cents))
            return $"${cents / 100f:0.##}";
        return "";
    }

    /// <summary>The price times `factor` written like the store price ("25.000 ₫" x2 -> "50.000 ₫", "$4.99" -> "$9.98"):
    /// the "before discount" price of the event popup. Falls back to the PlayFab "RM" price (cents, USD).</summary>
    public static string PriceTextScaled(ItemConfig packConfig, float factor)
    {
        string id = packConfig.itemId.ToString();
        string local = IAPManager.instan != null ? IAPManager.instan.GetLocalizedPrice(id) : null;
        decimal? value = IAPManager.instan != null ? IAPManager.instan.GetLocalizedPriceValue(id) : null;
        if (!string.IsNullOrEmpty(local) && value != null)
        {
            string scaled = ScalePriceString(local, value.Value * (decimal)factor);
            if (scaled != null) return scaled;
        }
        var prices = packConfig.catalogItem.VirtualCurrencyPrices;
        if (prices != null && prices.TryGetValue("RM", out var cents))
            return $"${cents * factor / 100f:0.##}";
        return "";
    }

    /// <summary>Puts `value` in place of the number inside a store price string, with the same decimal and group
    /// separators and the same number of decimals. Null when the string holds no number.</summary>
    public static string ScalePriceString(string price, decimal value)
    {
        int first = -1, last = -1;
        for (int i = 0; i < price.Length; i++)
            if (char.IsDigit(price[i])) { if (first < 0) first = i; last = i; }
        if (first < 0) return null;
        string number = price.Substring(first, last - first + 1);

        // decimal separator = the last '.' / ',' followed by 1-2 digits only; any other separator groups thousands
        char decimalSep = '\0', groupSep = '\0';
        int decimals = 0;
        int lastSep = Math.Max(number.LastIndexOf('.'), number.LastIndexOf(','));
        if (lastSep >= 0 && number.Length - lastSep - 1 <= 2)
        {
            decimalSep = number[lastSep];
            decimals = number.Length - lastSep - 1;
        }
        foreach (char c in number)
            if (!char.IsDigit(c) && c != decimalSep) { groupSep = c; break; }

        decimal rounded = Math.Round(value, decimals, MidpointRounding.AwayFromZero);
        string digits = rounded.ToString("F" + decimals, System.Globalization.CultureInfo.InvariantCulture);
        string intPart = decimals > 0 ? digits.Substring(0, digits.IndexOf('.')) : digits;
        string fracPart = decimals > 0 ? digits.Substring(digits.IndexOf('.') + 1) : "";
        if (groupSep != '\0')
        {
            var sb = new System.Text.StringBuilder();
            for (int i = 0; i < intPart.Length; i++)
            {
                if (i > 0 && (intPart.Length - i) % 3 == 0) sb.Append(groupSep);
                sb.Append(intPart[i]);
            }
            intPart = sb.ToString();
        }
        string formatted = decimals > 0 ? intPart + decimalSep + fracPart : intPart;
        return price.Substring(0, first) + formatted + price.Substring(last + 1);
    }

    public void OnBuyClick() => Buy(packConfig);

    public static void Buy(ItemConfig packConfig)
    {
        if (packConfig == null) return;
        if (IAPManager.instan == null || !IAPManager.instan.IsInitialized)
        {
            GUIManager.instan.CreatePopup<PopupNotify>(LocalizationManager.Localize("disconected"));
            return;
        }
        IAPManager.instan.BuyProductID(packConfig.itemId.ToString());
    }

    private void OnEnable()
    {
        // The localized price may arrive after the store popup was built.
        if (packConfig != null && txtPrice != null) txtPrice.text = GetPriceText();
    }

    IEnumerator CountTime(long expirationUnix)
    {
        var wait = new WaitForSecondsRealtime(1);
        while (true)
        {
            long remaining = expirationUnix - DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            if (remaining <= 0) break;
            var t = TimeSpan.FromSeconds(remaining);
            txtTimeRemaining.text = string.Format(LocalizationManager.Localize("date_exp_day"), t.Days, t.Hours, t.Minutes, t.Seconds);
            yield return wait;
        }
        countdown = null;
        gameObject.SetActive(false);
    }
}
