using UnityEngine;

namespace CyberTutorial
{
    public enum TutorialZoneKind
    {
        Hint,
        KillFall,
        Exit,
    }

    /// <summary>Trigger volume: shows a hint while inside, kills on fall, or finishes the tutorial at the exit.</summary>
    [RequireComponent(typeof(Collider))]
    public class TutorialZone : MonoBehaviour
    {
        [SerializeField] private TutorialZoneKind kind;
        [TextArea] [SerializeField] private string hint;

        private TutorialFlow flow;

        public TutorialZoneKind Kind => kind;
        public string Hint => hint;

        private void Awake()
        {
            flow = FindAnyObjectByType<TutorialFlow>();
        }

        private void OnTriggerEnter(Collider other)
        {
            var player = other.GetComponentInParent<PlayerHealth>();
            if (player == null) return;
            switch (kind)
            {
                case TutorialZoneKind.Hint: flow.ShowHint(this); break;
                case TutorialZoneKind.KillFall: player.Kill("추락"); break;
                case TutorialZoneKind.Exit: flow.Finish(); break;
            }
        }

        private void OnTriggerExit(Collider other)
        {
            if (kind == TutorialZoneKind.Hint && other.GetComponentInParent<PlayerHealth>() != null) flow.HideHint(this);
        }
    }
}
