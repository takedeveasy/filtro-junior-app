using UnityEngine;

public class Enemy : MonoBehaviour
{
    [SerializeField] private float velocidad = 2f;
    [SerializeField] private Transform puntoA;
    [SerializeField] private Transform puntoB;
    private Transform objetivo;

    void Start()
    {
        objetivo = puntoB;
    }

    void Update()
    {
        transform.position = Vector2.MoveTowards(transform.position, objetivo.position, velocidad * Time.deltaTime);
        if (Vector2.Distance(transform.position, objetivo.position) < 0.05f)
        {
            objetivo = objetivo == puntoA ? puntoB : puntoA;
        }
    }
}
