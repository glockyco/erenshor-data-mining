using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace Sprint.UI;

/// <summary>
/// Shows sprint as an icon in the first free slot of the player's buff bar.
/// </summary>
/// <remarks>
/// The game writes every entry of <c>Stats.StatusEffects</c> into the save file.
/// The icon is therefore a copy of a slot's visuals and never a status effect.
/// </remarks>
internal sealed class SprintIcon
{
    // Flight of Foot, the game's own run speed buff.
    private const string IconSpellId = "108204";

    private GameObject? _icon;
    private GameObject? _tooltip;
    private int _slot = -1;

    /// <summary>Shows the icon. Safe to call every frame.</summary>
    internal void Show(Stats player, float multiplier)
    {
        var slots = player.StatusIcons;
        if (_icon == null && !Create(slots, multiplier))
            return;

        int free = slots.FindIndex(static slot => !slot.Icon.enabled);
        if (free < 0)
        {
            Hide();
            return;
        }

        if (free != _slot)
        {
            _slot = free;
            _icon!.transform.position = slots[free].transform.position;
            _tooltip!.transform.position = slots[free].MyDesc.transform.position;
        }

        if (!_icon!.activeSelf)
        {
            SetText(multiplier);
            _icon.SetActive(true);
        }
    }

    /// <summary>Hides the icon and its tooltip.</summary>
    internal void Hide()
    {
        if (_icon != null && _icon.activeSelf)
            _icon.SetActive(false);
    }

    /// <summary>Removes the icon from the game's UI.</summary>
    internal void Remove()
    {
        if (_icon != null)
            UnityEngine.Object.Destroy(_icon);
        if (_tooltip != null)
            UnityEngine.Object.Destroy(_tooltip);
        _icon = null;
        _tooltip = null;
        _slot = -1;
    }

    private bool Create(List<StatusEffectIcon> slots, float multiplier)
    {
        if (slots.Count == 0 || GameData.SpellDatabase == null)
            return false;

        var template = slots[0];
        var spell = GameData.SpellDatabase.GetSpellByID(IconSpellId);
        if (spell == null || template.MyDesc == null)
            return false;

        Remove();
        _tooltip = UnityEngine.Object.Instantiate(
            template.MyDesc,
            template.MyDesc.transform.parent
        );
        _tooltip.name = "Sprint tooltip";
        _tooltip.SetActive(false);

        _icon = UnityEngine.Object.Instantiate(template.gameObject, template.transform.parent);
        _icon.name = "Sprint";
        // The copied component would clear the icon and read the tooltip from the slot's status effect.
        UnityEngine.Object.DestroyImmediate(_icon.GetComponent<StatusEffectIcon>());
        var image = _icon.GetComponent<Image>();
        image.sprite = spell.SpellIcon;
        image.enabled = true;
        _icon.AddComponent<SprintIconHover>().Tooltip = _tooltip;
        SetText(multiplier);
        return true;
    }

    private void SetText(float multiplier)
    {
        var text = _tooltip!.GetComponentInChildren<TextMeshProUGUI>(true);
        if (text != null)
            text.text = $"Sprint : {Mathf.RoundToInt((multiplier - 1f) * 100f)}% faster";
    }
}

/// <summary>Shows the tooltip while the pointer is over the sprint icon.</summary>
internal sealed class SprintIconHover : MonoBehaviour, IPointerEnterHandler, IPointerExitHandler
{
    internal GameObject? Tooltip { get; set; }

    public void OnPointerEnter(PointerEventData eventData) => SetTooltip(true);

    public void OnPointerExit(PointerEventData eventData) => SetTooltip(false);

    private void OnDisable() => SetTooltip(false);

    private void SetTooltip(bool visible)
    {
        if (Tooltip != null)
            Tooltip.SetActive(visible);
    }
}
