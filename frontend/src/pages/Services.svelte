<script>
  // « Connexion » : 3.4.0 — écran commun des applis maison (contrat 3, socle 0.11) pour Immich, le seul service
  // extérieur ; puis la carte de la Pellicule, le dossier que l'outil analyse (ce n'est pas un service).
  import { ecran } from '$lib/etat.svelte.js'
  import ServicesCommuns from '$lib/services/Services.svelte'
  const e = $derived(ecran.etat)
</script>

<ServicesCommuns etiquette="Éphéméride" lectureSeule={!!e.lecture_seule} ondeconnecte={() => ecran.ondeconnecte?.()} />

<section class="mt-3 rounded-2xl border bg-card p-5" aria-labelledby="pellicule">
  <h2 id="pellicule" class="mb-2 flex items-center gap-2 text-lg font-semibold">
    <span class={['inline-block size-2.5 rounded-full', e.dossier_present ? 'bg-valide' : 'bg-muted-foreground/50']}></span>La Pellicule
  </h2>
  <dl class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
    <dt class="text-muted-foreground">Dossier analysé</dt><dd class="min-w-0 break-words">{e.dossier}{e.dossier_present ? '' : ' (introuvable)'}</dd>
    <dt class="text-muted-foreground">Dernière analyse</dt><dd>{e.scanned_at || 'jamais'}</dd>
    {#if e.scanned_at}<dt class="text-muted-foreground">Fichiers</dt><dd>{e.stats.fichiers}, dont {e.stats.ok} sans rien à signaler</dd>{/if}
    <dt class="text-muted-foreground">Écriture</dt>
    <dd>{e.lecture_seule ? 'lecture seule (' + (e.lecture_seule_origine === 'maison' ? 'toute la maison' : 'cette appli') + ') : aucun fichier n’est modifié' : 'les dates sont écrites dans les fichiers, sur validation'}</dd>
  </dl>
</section>
