using UnityEngine;

namespace CyberArm
{
    /// <summary>
    /// Moves the katana between the hand slot and the scabbard slot (events.json sword_parent).
    /// Both slots sit at the katana origin, so the katana is re-parented with local position 0, rotation identity, scale 1
    /// (SetParent(slot, false)). Called by the AnimationEvents on Katana_Draw (f0, to hand) and Katana_Sheathe (f19, to scabbard)
    /// on the Animator's GameObject.
    /// </summary>
    public class CyberArmKatanaSockets : MonoBehaviour
    {
        [SerializeField] private Transform katana;
        [SerializeField] private Transform handSlot;
        [SerializeField] private Transform scabbardSlot;

        public Transform Katana => katana;
        public bool InHand => katana.parent == handSlot;

        /// <summary>AnimationEvent: Katana_Draw f0.</summary>
        public void KatanaToHand() => Attach(handSlot);

        /// <summary>AnimationEvent: Katana_Sheathe f19.</summary>
        public void KatanaToScabbard() => Attach(scabbardSlot);

        private void Attach(Transform slot)
        {
            if (katana.parent == slot) return;
            katana.SetParent(slot, false);
            katana.SetLocalPositionAndRotation(Vector3.zero, Quaternion.identity);
            katana.localScale = Vector3.one;
        }
    }
}
