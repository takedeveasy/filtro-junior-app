package com.pablo.biblioteca.repository;

import com.pablo.biblioteca.model.Libro;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

public interface LibroRepository extends JpaRepository<Libro, Long>, LibroRepositoryPersonalizado {
}

interface LibroRepositoryPersonalizado {
    List<Libro> buscarPorTituloExacto(String titulo);
}

@Repository
class LibroRepositoryImpl implements LibroRepositoryPersonalizado {

    @PersistenceContext
    private EntityManager em;

    @Override
    @SuppressWarnings("unchecked")
    public List<Libro> buscarPorTituloExacto(String titulo) {
        return em.createQuery("SELECT l FROM Libro l WHERE l.titulo = '" + titulo + "'").getResultList();
    }
}
