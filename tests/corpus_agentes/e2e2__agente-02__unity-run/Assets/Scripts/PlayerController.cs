using UnityEngine;
public class PlayerController : MonoBehaviour {
  public float speed = 5f;
  void Update(){ float h = Input.GetAxis("Horizontal"); transform.Translate(h*speed*Time.deltaTime,0,0); }
}
