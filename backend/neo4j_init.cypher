// Synapse Knowledge Graph Schema

// Constraints
CREATE CONSTRAINT note_slug IF NOT EXISTS FOR (n:Note) REQUIRE n.slug IS UNIQUE;
CREATE CONSTRAINT concept_name IF NOT EXISTS FOR (c:Concept) REQUIRE c.name IS UNIQUE;
CREATE CONSTRAINT source_url IF NOT EXISTS FOR (s:Source) REQUIRE s.url IS UNIQUE;

// Note nodes
// (:Note {slug, title, status, difficulty, digest_level, confidence})

// Concept nodes
// (:Concept {name, domain, description})

// Source nodes
// (:Source {url, type, title, authors, published})

// Relationships
// (:Note)-[:RELATED_TO {weight}]->(:Note)
// (:Note)-[:PREREQUISITE_OF]->(:Note)
// (:Note)-[:SUPPORTS]->(:Note)
// (:Note)-[:CONTRADICTS]->(:Note)
// (:Note)-[:DERIVED_FROM]->(:Source)
// (:Note)-[:INVOLVES_CONCEPT]->(:Concept)
// (:Concept)-[:PREREQUISITE_OF]->(:Concept)
// (:Concept)-[:RELATED_TO {weight}]->(:Concept)

// Full-text index on Note title
CREATE FULLTEXT INDEX note_title IF NOT EXISTS FOR (n:Note) ON EACH [n.title];

// Index on concept domain
CREATE INDEX concept_domain IF NOT EXISTS FOR (c:Concept) ON (c.domain);
