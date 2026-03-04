# Demo Questions – MCP RAG Server

Copy-paste these prompts one by one into Claude Desktop (with the MCP server connected).  
Each prompt is designed to trigger one or more tools.

---

## 1. Revenue by product (db_query)

```
Quel est le chiffre d'affaires total par produit pour les commandes complétées ?
Trie par CA décroissant.
```
*Expected tools: `db_query`*

---

## 2. CA du mois dernier + procédure de remise (db_query + rag_search)

```
Quel est le CA réalisé en février 2025 par catégorie de produit ?
Et quelle est la procédure interne pour accorder une remise commerciale ?
```
*Expected tools: `db_query` + `rag_search` + `rag_get` (for citation)*

---

## 3. Top clients B2B (db_query)

```
Quels sont les 3 clients B2B qui ont généré le plus de revenus sur l'ensemble des commandes complétées ?
```
*Expected tools: `db_query`*

---

## 4. Politique de retours (rag_search + rag_get)

```
Quelle est la politique de retours et remboursements de l'entreprise ?
Cite le passage exact du document interne.
```
*Expected tools: `rag_search` + `rag_get`*

---

## 5. Commandes en attente (db_query)

```
Liste toutes les commandes avec le statut "pending" : numéro de commande, client, date, et montant total.
```
*Expected tools: `db_query`*

---

## 6. Procédure d'onboarding (rag_search)

```
Quelles sont les étapes d'onboarding pour un nouveau client professionnel ?
```
*Expected tools: `rag_search`*

---

## 7. Panier moyen par segment (db_query)

```
Quel est le panier moyen des commandes complétées pour les clients B2B vs B2C ?
```
*Expected tools: `db_query`*

---

## 8. SLA et délais de livraison (rag_search + rag_get)

```
Quels sont les délais de livraison garantis et les SLA du support ?
Cite les sources internes.
```
*Expected tools: `rag_search` + `rag_get`*

---

## 9. Combiné : stock Software + politique tarifaire (db_query + rag_search)

```
Combien de produits appartiennent à la catégorie "Software" et quel est leur prix unitaire ?
Par ailleurs, quelle est la politique tarifaire pour les remises volume ?
```
*Expected tools: `db_query` + `rag_search`*

---

## 10. Question hors-scope RAG (should trigger clarification)

```
Quelle est la procédure pour les réclamations fournisseurs étrangers ?
```
*Expected behavior: `rag_search` returns no relevant results → Claude says it didn't find relevant internal documentation and asks for clarification.*

---

## Tips

- If Claude does not call a tool, try rephrasing to be more explicit: *"Use the available tools to…"*
- Check the MCP server logs to see which tools were invoked.
- You can ask Claude to always cite `doc_id` and `chunk_id` when using RAG results.
