"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import type { FieldPath, RegisterOptions } from "react-hook-form";

import { ApiError, applyFieldErrors } from "@/lib/api";
import { useCreateProcess, useDraftProcess } from "@/lib/api/queries";
import type { ProcessCreate, ProcessDraft } from "@/lib/api/queries";
import { INPUT_TYPES, INTEGRATION_READINESS, LEVELS } from "@/lib/format/options";
import type { InputType, IntegrationReadiness, Level } from "@/lib/format/options";

import { Button } from "./button";
import { CheckboxField, NumberField, SelectField, TextField } from "./field";
import { Note } from "./note";
import { Panel } from "./panel";
import { ProcessForm } from "./process-form";
import { FrequencyFields, frequencyBody, frequencyValues } from "./step-frequency";

// RS-99: Other with AI drafts on. The person describes the process, the AI drafts its steps
// (RS-98) and the review shows every value it suggested with the AI badge until the person
// keeps or changes it. Nothing is created while a badge remains, and the figures stay the
// person's to type, as with a template (hard rule 2). When the AI cannot draft, the manual
// form opens with the reason.

type Phase =
  | { kind: "describe" }
  | { kind: "review"; draft: ProcessDraft }
  | { kind: "manual"; reason?: string };

/** The description for the AI, then the review of its draft or the manual form. */
export function DraftStart() {
  const [phase, setPhase] = useState<Phase>({ kind: "describe" });
  if (phase.kind === "review") return <DraftReview draft={phase.draft} />;
  if (phase.kind === "manual") return <ManualStart reason={phase.reason} />;
  return (
    <DescribeForm
      onDraft={(draft) => setPhase({ kind: "review", draft })}
      onManual={(reason) => setPhase({ kind: "manual", reason })}
    />
  );
}

/** The blank form of a new process, with the reason the AI could not draft it. */
function ManualStart({ reason }: { reason?: string }) {
  return (
    <Panel id="new-process-title" title="Process" className="max-w-3xl">
      {reason && (
        <Note role="note">
          <p>{reason}</p>
          <p>Fill in the process and its steps yourself.</p>
        </Note>
      )}
      <ProcessForm />
    </Panel>
  );
}

function DescribeForm({
  onDraft,
  onManual,
}: {
  onDraft: (draft: ProcessDraft) => void;
  onManual: (reason?: string) => void;
}) {
  const draft = useDraftProcess();
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<{ description: string }>({ defaultValues: { description: "" } });

  const submit = handleSubmit(({ description }) => {
    draft.mutate(description.trim(), {
      onSuccess: onDraft,
      onError: (error) => {
        if (error instanceof ApiError && error.isFieldError) {
          applyFieldErrors(error, setError, ["description"]);
        } else if (error instanceof ApiError && error.status === 422) {
          // Not a business process (RS-100): the person rewrites the description.
          setError("description", { message: error.message });
        } else {
          // The LLM is down, today's drafts are used up or the proxy limited the requests.
          onManual(error.message);
        }
      },
    });
  });

  return (
    <Panel id="describe-title" title="Describe the process" className="max-w-3xl">
      <form onSubmit={submit} noValidate className="grid gap-4">
        <TextField
          id="draft-description"
          label="Description"
          required
          multiline
          hint="In your own words and in any language: what starts it, who does what, what it produces. The AI drafts the steps and never proposes a number; you review every value before anything is saved."
          error={errors.description?.message}
          register={register("description", {
            validate: (value) => value.trim() !== "" || "Describe the process.",
          })}
        />
        <div className="flex flex-wrap gap-3">
          <Button
            variant="primary"
            type="submit"
            pending={draft.isPending}
            pendingLabel="Drafting…"
          >
            Draft with AI
          </Button>
          <Button variant="secondary" type="button" onClick={() => onManual()}>
            Fill in by hand
          </Button>
        </div>
      </form>
    </Panel>
  );
}

// Values travel as typed; the API validates and converts them (hard rule 7). Lists are
// edited as text: tools separated by commas, problems one per line.
type StepValues = {
  name: string;
  description: string;
  responsible_role: string;
  tools: string;
  input_description: string;
  output_description: string;
  problems: string;
  repetitiveness: string;
  rule_clarity: string;
  input_type: string;
  integration_readiness: string;
  criticality: string;
  requires_human_judgement: boolean;
  requires_human_approval: boolean;
  handles_sensitive_data: boolean;
  minutes_per_execution: string;
  frequency: string;
  exception_frequency: string;
};
type Values = {
  name: string;
  owner: string;
  executions_per_month: string;
  hourly_cost: string;
  description: string;
  steps: StepValues[];
};

const TEXT_TRAITS = [
  "name",
  "description",
  "responsible_role",
  "tools",
  "input_description",
  "output_description",
  "problems",
] as const;
const CHOICE_TRAITS = [
  "repetitiveness",
  "rule_clarity",
  "input_type",
  "integration_readiness",
  "criticality",
  "requires_human_judgement",
  "requires_human_approval",
  "handles_sensitive_data",
] as const;
const STEP_FIGURES = ["minutes_per_execution", "frequency", "exception_frequency"] as const;
const PROCESS_FIELDS: FieldPath<Values>[] = [
  "name",
  "owner",
  "executions_per_month",
  "hourly_cost",
  "description",
];

function toValues(draft: ProcessDraft): Values {
  return {
    name: draft.name,
    owner: "",
    executions_per_month: "",
    hourly_cost: "",
    description: draft.description,
    steps: draft.steps.map((step) => ({
      name: step.name,
      description: step.description,
      responsible_role: step.responsible_role,
      tools: (step.tools ?? []).join(", "),
      input_description: step.input_description,
      output_description: step.output_description,
      problems: (step.problems ?? []).join("\n"),
      repetitiveness: step.repetitiveness,
      rule_clarity: step.rule_clarity,
      input_type: step.input_type,
      integration_readiness: step.integration_readiness,
      criticality: step.criticality,
      requires_human_judgement: step.requires_human_judgement,
      requires_human_approval: step.requires_human_approval,
      handles_sensitive_data: step.handles_sensitive_data,
      minutes_per_execution: "",
      ...frequencyValues(),
    })),
  };
}

/**
 * The values the AI suggested. A text it left empty suggests nothing; every choice and flag
 * is a suggestion, since "no sensitive data" is as much the AI's claim as "sensitive data".
 */
function suggestedPaths(values: Values): Set<string> {
  const paths = new Set<string>();
  if (values.name.trim()) paths.add("name");
  if (values.description.trim()) paths.add("description");
  values.steps.forEach((step, index) => {
    for (const key of TEXT_TRAITS) if (step[key].trim()) paths.add(`steps.${index}.${key}`);
    for (const key of CHOICE_TRAITS) paths.add(`steps.${index}.${key}`);
  });
  return paths;
}

const split = (text: string, separator: string | RegExp) =>
  text
    .split(separator)
    .map((part) => part.trim())
    .filter(Boolean);

function toBody(values: Values): ProcessCreate {
  return {
    name: values.name.trim(),
    owner: values.owner.trim() || null,
    // The API parses numbers; the generated type says number, the wire carries text.
    executions_per_month: values.executions_per_month as unknown as number,
    hourly_cost: values.hourly_cost.trim() || null,
    description: values.description.trim(),
    steps: values.steps.map((step) => ({
      name: step.name.trim(),
      description: step.description.trim(),
      responsible_role: step.responsible_role.trim(),
      tools: split(step.tools, ","),
      input_description: step.input_description.trim(),
      output_description: step.output_description.trim(),
      problems: split(step.problems, /\r?\n/),
      // A value the client does not list goes back as it came, so the casts only widen.
      repetitiveness: step.repetitiveness as Level,
      rule_clarity: step.rule_clarity as Level,
      input_type: step.input_type as InputType,
      integration_readiness: step.integration_readiness as IntegrationReadiness,
      criticality: step.criticality as Level,
      requires_human_judgement: step.requires_human_judgement,
      requires_human_approval: step.requires_human_approval,
      handles_sensitive_data: step.handles_sensitive_data,
      minutes_per_execution: step.minutes_per_execution,
      ...frequencyBody(step),
    })),
  };
}

const filled = (message: string) => (value: string) => value.trim() !== "" || message;

function stillSuggested(count: number): string {
  return count === 1
    ? "1 value still carries the AI badge. Keep or change it to create the process."
    : `${count} values still carry the AI badge. Keep or change them to create the process.`;
}

/** The AI draft with every suggested value marked, and the figures only the person knows. */
function DraftReview({ draft }: { draft: ProcessDraft }) {
  const router = useRouter();
  const create = useCreateProcess();
  const [formError, setFormError] = useState<string[]>([]);
  const [initial] = useState(() => toValues(draft));
  const [pending, setPending] = useState(() => suggestedPaths(initial));
  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({ defaultValues: initial });
  const { fields } = useFieldArray({ control, name: "steps" });
  const steps = useWatch({ control, name: "steps" });

  const own = (paths: string[]) =>
    setPending((current) => {
      if (!paths.some((path) => current.has(path))) return current;
      const next = new Set(current);
      for (const path of paths) next.delete(path);
      return next;
    });
  const keep = (prefix: string) => own([...pending].filter((path) => path.startsWith(prefix)));
  // Changing a value makes it the person's: its badge goes at once.
  const field = (path: FieldPath<Values>, options: RegisterOptions<Values> = {}) => ({
    suggested: pending.has(path),
    register: register(path, { ...options, onChange: () => own([path]) }),
  });

  // Step paths come first, so a step's "name" never lands on the process name.
  const names: FieldPath<Values>[] = [
    ...draft.steps.flatMap((_, index) =>
      [...TEXT_TRAITS, ...CHOICE_TRAITS, ...STEP_FIGURES].map(
        (key) => `steps.${index}.${key}` as const,
      ),
    ),
    ...PROCESS_FIELDS,
  ];

  const submit = handleSubmit((values) => {
    setFormError([]);
    create.mutate(toBody(values), {
      onSuccess: (process) => router.push(`/processes/${process.id}`),
      onError: (error) => {
        if (error instanceof ApiError && error.isFieldError) {
          setFormError(applyFieldErrors(error, setError, names));
        }
      },
    });
  });

  const processPending = pending.has("name") || pending.has("description");

  return (
    <Panel id="draft-review-title" title="Review the AI draft" className="max-w-3xl">
      <p className="mb-5 text-sm text-muted">
        The AI drafted these steps from your description. Each value it suggested carries the AI
        badge: keep it or change it. Nothing is saved until every value is yours, and the figures of
        your company are yours to type: the AI never proposes one.
      </p>
      <form onSubmit={submit} noValidate className="grid gap-4">
        <fieldset className="grid gap-4 rounded-[10px] border border-line p-4 sm:grid-cols-2">
          <legend className="px-1.5 text-sm font-semibold">Process</legend>
          <TextField
            id="draft-name"
            label="Name"
            required
            error={errors.name?.message}
            {...field("name")}
          />
          <TextField
            id="draft-owner"
            label="Owner"
            error={errors.owner?.message}
            register={register("owner")}
          />
          <NumberField
            id="draft-executions_per_month"
            label="Executions per month"
            integer
            required
            error={errors.executions_per_month?.message}
            register={register("executions_per_month", {
              validate: filled("Enter the executions per month."),
            })}
          />
          <NumberField
            id="draft-hourly_cost"
            label="Hourly cost"
            hint="Leave empty if unknown. Unknown is not free."
            error={errors.hourly_cost?.message}
            register={register("hourly_cost")}
          />
          <TextField
            id="draft-process-description"
            label="Description"
            multiline
            wide
            error={errors.description?.message}
            {...field("description")}
          />
          {processPending && (
            <div className="sm:col-span-2">
              <Button
                variant="secondary"
                type="button"
                onClick={() => own(["name", "description"])}
              >
                Keep AI values
              </Button>
            </div>
          )}
        </fieldset>
        <ol className="grid gap-4">
          {fields.map((item, index) => {
            const prefix = `steps.${index}.`;
            const stepErrors = errors.steps?.[index];
            const id = (key: string) => `draft-step-${index}-${key}`;
            const path = (key: keyof StepValues) => `steps.${index}.${key}` as const;
            const stepPending = [...pending].some((candidate) => candidate.startsWith(prefix));
            return (
              <li key={item.id}>
                <fieldset className="grid gap-4 rounded-[10px] border border-line p-4 sm:grid-cols-2">
                  <legend className="px-1.5 text-sm font-semibold">
                    {index + 1}. {steps?.[index]?.name.trim() || "Untitled step"}
                  </legend>
                  <TextField
                    id={id("name")}
                    label="Step name"
                    required
                    error={stepErrors?.name?.message}
                    {...field(path("name"))}
                  />
                  <TextField
                    id={id("responsible_role")}
                    label="Responsible role"
                    error={stepErrors?.responsible_role?.message}
                    {...field(path("responsible_role"))}
                  />
                  <TextField
                    id={id("description")}
                    label="Step description"
                    multiline
                    wide
                    error={stepErrors?.description?.message}
                    {...field(path("description"))}
                  />
                  <TextField
                    id={id("tools")}
                    label="Tools"
                    hint="Separate them with commas."
                    error={stepErrors?.tools?.message}
                    {...field(path("tools"))}
                  />
                  <TextField
                    id={id("input_description")}
                    label="Input"
                    error={stepErrors?.input_description?.message}
                    {...field(path("input_description"))}
                  />
                  <TextField
                    id={id("output_description")}
                    label="Output"
                    error={stepErrors?.output_description?.message}
                    {...field(path("output_description"))}
                  />
                  <TextField
                    id={id("problems")}
                    label="Problems"
                    hint="One per line."
                    multiline
                    error={stepErrors?.problems?.message}
                    {...field(path("problems"))}
                  />
                  <SelectField
                    id={id("repetitiveness")}
                    label="Repetitiveness"
                    options={LEVELS}
                    current={initial.steps[index]?.repetitiveness}
                    {...field(path("repetitiveness"))}
                  />
                  <SelectField
                    id={id("rule_clarity")}
                    label="Rule clarity"
                    options={LEVELS}
                    current={initial.steps[index]?.rule_clarity}
                    {...field(path("rule_clarity"))}
                  />
                  <SelectField
                    id={id("input_type")}
                    label="Input type"
                    options={INPUT_TYPES}
                    current={initial.steps[index]?.input_type}
                    {...field(path("input_type"))}
                  />
                  <SelectField
                    id={id("integration_readiness")}
                    label="Integration readiness"
                    options={INTEGRATION_READINESS}
                    current={initial.steps[index]?.integration_readiness}
                    {...field(path("integration_readiness"))}
                  />
                  <SelectField
                    id={id("criticality")}
                    label="Criticality"
                    options={LEVELS}
                    current={initial.steps[index]?.criticality}
                    {...field(path("criticality"))}
                  />
                  <div className="flex flex-wrap gap-x-6 sm:col-span-2">
                    <CheckboxField
                      id={id("requires_human_judgement")}
                      label="Requires human judgement"
                      {...field(path("requires_human_judgement"))}
                    />
                    <CheckboxField
                      id={id("requires_human_approval")}
                      label="Requires human approval"
                      {...field(path("requires_human_approval"))}
                    />
                    <CheckboxField
                      id={id("handles_sensitive_data")}
                      label="Handles sensitive data"
                      {...field(path("handles_sensitive_data"))}
                    />
                  </div>
                  <NumberField
                    id={id("minutes_per_execution")}
                    label="Minutes per execution"
                    required
                    error={stepErrors?.minutes_per_execution?.message}
                    register={register(`steps.${index}.minutes_per_execution`, {
                      validate: filled("Enter the minutes per execution."),
                    })}
                  />
                  <FrequencyFields
                    idPrefix={`draft-step-${index}`}
                    frequency={{
                      register: register(path("frequency")),
                      error: stepErrors?.frequency?.message,
                    }}
                    exceptions={{
                      register: register(path("exception_frequency")),
                      error: stepErrors?.exception_frequency?.message,
                    }}
                  />
                  {stepPending && (
                    <div className="sm:col-span-2">
                      <Button variant="secondary" type="button" onClick={() => keep(prefix)}>
                        Keep AI values
                      </Button>
                    </div>
                  )}
                </fieldset>
              </li>
            );
          })}
        </ol>
        {formError.length > 0 && (
          <p role="alert" className="text-[13px] whitespace-pre-line text-bad">
            {formError.join(" ")}
          </p>
        )}
        {pending.size > 0 && (
          <p className="text-[13px] text-muted">{stillSuggested(pending.size)}</p>
        )}
        <div>
          <Button
            variant="primary"
            type="submit"
            disabled={pending.size > 0}
            pending={create.isPending}
            pendingLabel="Creating…"
          >
            Create process
          </Button>
        </div>
      </form>
    </Panel>
  );
}
