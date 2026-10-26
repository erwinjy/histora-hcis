/**
 * 写操作的统一原语（D1-3 PHASE 2）。
 *
 * 存在的理由是把三条 Owner 规则做成**一处**实现，而不是让每一屏各自发挥：
 *  1. 不可用的动作要**禁用并给出准确原因**，不留点了没反应的死按钮；
 *  2. 失败要显示后端自己的 code 原词，不翻译、不改写成"操作失败"；
 *  3. 不许用静态数据顶替成功写入 —— 所以这里没有任何 fallback 数据，
 *     `data` 只可能是后端真的返回的东西，或者 null。
 *
 * 另外：`pending` 期间按钮必须禁用，否则用户连点会发出多个真实写请求，
 * 而"重复提交"在后端是有语义的（例如目标库已选会回 TARGET_LIBRARY_ALREADY_SELECTED）。
 */
import { useCallback, useState } from 'react';
import { ApiError, writeAvailability } from '@/api/client';
import { WriteValidationError } from '@/api/writeOps';
import { Button } from '@/components/ui/button';

export type WritePhase = 'idle' | 'pending' | 'ok' | 'error';

export interface WriteState<T> {
  phase: WritePhase;
  /** 后端真实返回体；没成功过就是 null。绝不填一个"看起来对"的默认对象。 */
  data: T | null;
  /** 后端 detail.code 原词，或传输层/校验层的具名码。 */
  code: string | null;
  message: string | null;
  status: number | null;
  /** 这次动作实际打到的 method + path，用于把"UI 点了"与"请求发了"对上。 */
  target: string | null;
  /** 操作的稳定名字（例如 `libraryOps.updateRoot`）。屏幕上与证据里都用它指认同一次动作，
   *  否则同一个 `POST /api/libraries/x/root` 到底是哪一条业务操作只能靠猜。 */
  operation: string | null;
  /** 这一次提交的发起时刻（ISO），用于把界面上的成功与日志里的一条请求对时。 */
  startedAt: string | null;
}

const IDLE: WriteState<never> = {
  phase: 'idle', data: null, code: null, message: null, status: null, target: null,
  operation: null, startedAt: null,
};

function classify(error: unknown): { code: string; message: string; status: number | null } {
  if (error instanceof ApiError) {
    return { code: error.code, message: error.message, status: error.status };
  }
  if (error instanceof WriteValidationError) {
    return { code: error.code, message: error.message, status: null };
  }
  if (error instanceof Error) {
    return { code: error.name || 'UNKNOWN_ERROR', message: error.message, status: null };
  }
  return { code: 'UNKNOWN_ERROR', message: String(error), status: null };
}

export function useWrite<T>() {
  const [state, setState] = useState<WriteState<T>>(IDLE as WriteState<T>);
  const availability = writeAvailability();

  const run = useCallback(async (action: () => Promise<T>, target?: string,
                                 operation?: string) => {
    const startedAt = new Date().toISOString();
    setState({ phase: 'pending', data: null, code: null, message: null,
      status: null, target: target ?? null, operation: operation ?? null, startedAt });
    try {
      const data = await action();
      setState({ phase: 'ok', data, code: null, message: null, status: null,
        target: target ?? null, operation: operation ?? null, startedAt });
      return data;
    } catch (error) {
      const { code, message, status } = classify(error);
      setState({ phase: 'error', data: null, code, message, status, target: target ?? null,
        operation: operation ?? null, startedAt });
      return null;
    }
  }, []);

  const reset = useCallback(() => setState(IDLE as WriteState<T>), []);
  return { state, run, reset, availability };
}

/** 一行状态文字：成功只显示"后端真的回了什么"，失败显示后端原词。 */
export function WriteOutcome<T>({ state, describe }: {
  state: WriteState<T>;
  describe?: (data: T) => string;
}) {
  if (state.phase === 'idle') return null;
  const who = [state.operation, state.target].filter(Boolean).join(' · ');
  if (state.phase === 'pending') {
    return <p className="readout text-[11px] text-t3">执行中…{who ? ` ${who}` : ''}</p>;
  }
  if (state.phase === 'error') {
    return (
      <p className="text-[11px] leading-relaxed text-chipoppose">
        <span className="readout">{state.code}</span>
        {state.status ? <span className="readout text-t4"> HTTP {state.status}</span> : null}
        {state.message ? <span className="text-t2">　{state.message}</span> : null}
        {who ? <span className="readout text-t4">　{who}</span> : null}
      </p>
    );
  }
  return (
    <p className="text-[11px] leading-relaxed text-chipsupport">
      已写入{who ? <span className="readout text-t4"> {who}</span> : null}
      {state.data !== null && state.data !== undefined ? (
        <span className="readout ml-1 max-w-[520px] truncate text-t3"
              title={JSON.stringify(state.data)}>
          {describe ? describe(state.data) : JSON.stringify(state.data)}
        </span>
      ) : <span className="text-t3">　后端返回空体（未记录）</span>}
    </p>
  );
}

/** 写动作按钮：不可用就禁用并说明原因，绝不渲染成一个点了没反应的按钮。 */
export function WriteButton({ label, state, onSubmit, blockedReason, hint }: {
  label: string;
  state: { phase: WritePhase };
  onSubmit: () => void;
  /** 调用方自己的前置条件不满足时给的原因（例如"先选一行"）。 */
  blockedReason?: string | null;
  hint?: string;
}) {
  const availability = writeAvailability();
  const reason = !availability.available
    ? availability.reason
    : blockedReason ?? null;
  const busy = state.phase === 'pending';
  return (
    <div className="flex flex-col gap-1">
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={Boolean(reason) || busy}
        onClick={onSubmit}
        title={reason ?? hint}
        className="readout text-[11.5px]"
      >
        {busy ? '执行中…' : label}
      </Button>
      {reason ? <p className="max-w-[460px] text-[11px] leading-relaxed text-t4">{reason}</p> : null}
    </div>
  );
}

/** 破坏性/改身份的动作：两步确认。第一次点击只把按钮换成"确认执行"，第二次才真的发请求。
 *
 *  为什么不弹一个 modal：这套界面里没有 modal 层，加一层就是改视觉（Owner 不许）。
 *  两次点击在本机桌面上是够的：误点一次不会写，第二次是明确的意图表达。
 *  8 秒内没有第二次点击就自己退回原样 —— 免得一个"确认"按钮长时间挂着等人误点。
 */
export function ConfirmWriteButton({ label, confirmLabel, state, onSubmit, blockedReason, hint,
                                    what }: {
  label: string;
  confirmLabel?: string;
  state: { phase: WritePhase };
  onSubmit: () => void;
  blockedReason?: string | null;
  hint?: string;
  /** 这句话会被写在确认态里，说明这一次确认到底会改什么。 */
  what?: string;
}) {
  const [armed, setArmed] = useState(false);
  const availability = writeAvailability();
  const reason = !availability.available ? availability.reason : blockedReason ?? null;
  const busy = state.phase === 'pending';

  const arm = () => {
    setArmed(true);
    window.setTimeout(() => setArmed(false), 8000);
  };

  return (
    <div className="flex flex-col gap-1">
      <Button
        type="button"
        size="sm"
        variant={armed ? 'default' : 'outline'}
        disabled={Boolean(reason) || busy}
        onClick={() => { if (armed) { setArmed(false); onSubmit(); } else { arm(); } }}
        title={reason ?? hint}
        className="readout text-[11.5px]"
      >
        {busy ? '执行中…' : armed ? (confirmLabel ?? `确认执行：${label}`) : label}
      </Button>
      {armed && !reason ? (
        <p className="max-w-[460px] text-[11px] leading-relaxed text-gap">
          {what ?? '再次点击才会真的发请求；现在还没写任何东西。'}
        </p>
      ) : null}
      {reason ? <p className="max-w-[460px] text-[11px] leading-relaxed text-t4">{reason}</p> : null}
    </div>
  );
}
