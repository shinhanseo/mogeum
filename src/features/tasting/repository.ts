import type { SupabaseClient } from '@supabase/supabase-js';
import { serializeAnswers } from './answers';
import type { TastingDraft } from './draft';
export const TASTING_REQUEST_TIMEOUT_MS = 20_000;
export function tastingRepository(client: SupabaseClient, timeoutMs = TASTING_REQUEST_TIMEOUT_MS) {
  return {
    async context(recordId: string) {
      const { data, error } = await client.from('tasting_records').select('id,category,revision,entered_name').eq('id', recordId).abortSignal(AbortSignal.timeout(timeoutMs)).single();
      if (error) throw error;
      return data;
    },
    async save(draft: TastingDraft, operationId: string, expectedRevision: number, note: string, edited: boolean) {
      // Freeze once: retries must keep both the idempotency key and payload.
      const answers = serializeAnswers(draft).map(answer => ({ ...answer, descriptorCodes: [...answer.descriptorCodes] }));
      const payload = { mode: draft.mode, catalog: draft.catalogVersion, answers, note, edited };
      const request = {
        p_record_id: draft.recordId, p_operation_id: operationId, p_expected_revision: expectedRevision,
        p_mode: draft.mode, p_catalog_version: draft.catalogVersion, p_answers: answers, p_note: note, p_edited: edited,
      };
      const deadline = Date.now() + timeoutMs;
      const remaining = () => Math.max(1, deadline - Date.now());
      const requestBudget = Math.max(1, Math.floor(timeoutMs * 0.45));
      const receiptBudget = Math.max(1, Math.min(1000, Math.floor(timeoutMs * 0.05)));
      for (let attempt = 0; attempt < 2; attempt++) {
        const { data, error, status } = await client.rpc('save_tasting_note', request)
          .abortSignal(AbortSignal.timeout(Math.min(remaining(), requestBudget)));
        if (!error) {
          if (!data || typeof data.recordId !== 'string' || typeof data.revision !== 'number') throw new Error('Invalid note response');
          return data as { recordId: string; revision: number; replayed: boolean };
        }
        // Validation, permission and revision conflicts must reach the caller unchanged.
        if (status !== 0 && !(status >= 500 && status < 600)) throw error;
        // A timed-out POST may have committed. Confirm its exact receipt under RLS
        // before asking a person to retry or sending the same operation again.
        try {
          const receipt = await client.from('record_notes')
            .select('last_operation_id,last_save_payload,record:tasting_records(revision)')
            .eq('record_id', draft.recordId)
            .abortSignal(AbortSignal.timeout(Math.min(remaining(), receiptBudget))).maybeSingle();
          const row = receipt.data;
          const record = row?.record as { revision?: number } | null;
          if (!receipt.error && row?.last_operation_id === operationId &&
              stableJson(row.last_save_payload) === stableJson(payload) && typeof record?.revision === 'number') {
            return { recordId: draft.recordId, revision: record.revision, replayed: true };
          }
        } catch {
          // Receipt lookup is best effort; it cannot establish success when offline.
        }
        if (attempt === 1 || Date.now() >= deadline) throw error;
      }
      throw new Error('Note save did not complete');
    },
  };
}

/** Postgres jsonb key order differs from the submitted JSON object order. */
function stableJson(value: unknown): string {
  const normalize = (v: unknown): unknown => {
    if (Array.isArray(v)) return v.map(normalize);
    if (v !== null && typeof v === 'object') return Object.fromEntries(
      Object.entries(v).sort(([a], [b]) => a.localeCompare(b)).map(([k, x]) => [k, normalize(x)]),
    );
    return v;
  };
  return JSON.stringify(normalize(value));
}
