using UnityEngine;
public class Player : MonoBehaviour { public float speed = 5f; void Update(){ transform.Translate(Input.GetAxis("Horizontal")*speed*Time.deltaTime,0,0);} }
