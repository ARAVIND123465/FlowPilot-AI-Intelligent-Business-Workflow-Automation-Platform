import { useState, type FormEvent } from 'react'
import { Workflow } from 'lucide-react'
import { Modal } from '../ui/Modal'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'
import { Button } from '../ui/Button'
import type {
  WorkflowRecord,
  WorkflowStatus,
  WorkflowTrigger,
} from '../../data/mockWorkflows'
import { cn } from '../../utils/cn'

export interface WorkflowFormPayload {
  name: string
  description: string
  trigger: WorkflowTrigger
  status: WorkflowStatus
}

interface WorkflowFormModalProps {
  isOpen: boolean
  mode: 'create' | 'edit'
  initialWorkflow?: WorkflowRecord | null
  onClose: () => void
  onSubmit: (payload: WorkflowFormPayload) => void
}

/**
 * Reusable modal form for creating a new workflow or editing an existing one.
 */
export function WorkflowFormModal({
  isOpen,
  mode,
  initialWorkflow,
  onClose,
  onSubmit,
}: WorkflowFormModalProps) {
  const [name, setName] = useState(initialWorkflow?.name ?? '')
  const [description, setDescription] = useState(
    initialWorkflow?.description ?? '',
  )
  const [trigger, setTrigger] = useState<WorkflowTrigger>(
    initialWorkflow?.trigger ?? 'New Order',
  )
  const [status, setStatus] = useState<WorkflowStatus>(
    initialWorkflow?.status ?? 'Draft',
  )
  const [errors, setErrors] = useState<{
    name?: string
    description?: string
  }>({})
  const [isSaving, setIsSaving] = useState(false)

  const validate = (): boolean => {
    const nextErrors: { name?: string; description?: string } = {}
    if (!name.trim()) {
      nextErrors.name = 'Workflow name is required.'
    } else if (name.trim().length < 2) {
      nextErrors.name = 'Workflow name must be at least 2 characters.'
    }

    if (!description.trim()) {
      nextErrors.description = 'Description is required.'
    } else if (description.trim().length < 6) {
      nextErrors.description = 'Please enter at least 6 characters.'
    }

    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!validate()) return

    setIsSaving(true)
    window.setTimeout(() => {
      setIsSaving(false)
      onSubmit({
        name: name.trim(),
        description: description.trim(),
        trigger,
        status,
      })
    }, 350)
  }

  const statusOptions =
    mode === 'create'
      ? [
          { value: 'Draft', label: 'Draft — Stage without running automatically' },
          { value: 'Active', label: 'Active — Ready to respond to triggers' },
        ]
      : [
          { value: 'Active', label: 'Active' },
          { value: 'Draft', label: 'Draft' },
          { value: 'Paused', label: 'Paused' },
        ]

  return (
    <Modal
      isOpen={isOpen}
      onClose={() => {
        if (!isSaving) onClose()
      }}
      title={mode === 'create' ? 'Create Workflow' : 'Edit Workflow'}
      description={
        mode === 'create'
          ? 'Configure a new business automation workflow in your workspace (UI demo).'
          : 'Update workflow metadata, trigger configuration, or status.'
      }
      size="md"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={isSaving}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="workflow-form"
            isLoading={isSaving}
            loadingText={mode === 'create' ? 'Creating...' : 'Saving...'}
          >
            {mode === 'create' ? 'Create' : 'Save Changes'}
          </Button>
        </>
      }
    >
      <form
        id="workflow-form"
        onSubmit={handleSubmit}
        noValidate
        className="space-y-4"
      >
        <Input
          label="Workflow Name"
          placeholder="e.g. Order Processing Automation"
          value={name}
          onChange={(e) => {
            setName(e.target.value)
            if (errors.name) setErrors((prev) => ({ ...prev, name: undefined }))
          }}
          error={errors.name}
          leftIcon={<Workflow className="h-4 w-4" />}
          required
        />

        <div className="space-y-1.5">
          <label
            htmlFor="workflow-description"
            className="block text-sm font-medium text-navy-900"
          >
            Description
            <span className="ml-0.5 text-rose-600" aria-hidden="true">
              *
            </span>
          </label>
          <textarea
            id="workflow-description"
            rows={3}
            value={description}
            onChange={(e) => {
              setDescription(e.target.value)
              if (errors.description) {
                setErrors((prev) => ({ ...prev, description: undefined }))
              }
            }}
            placeholder="Describe what this workflow automates and its expected outcome..."
            aria-invalid={Boolean(errors.description)}
            className={cn(
              'block w-full rounded-lg border bg-white px-3 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 transition-colors focus:outline-none focus:ring-4',
              errors.description
                ? 'border-rose-300 focus:border-rose-500 focus:ring-rose-500/15'
                : 'border-slate-300 hover:border-slate-400 focus:border-brand-600 focus:ring-brand-500/15',
            )}
          />
          {errors.description && (
            <p className="text-xs font-medium text-rose-600" role="alert">
              {errors.description}
            </p>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Select
            label="Trigger Type"
            value={trigger}
            onChange={(e) => setTrigger(e.target.value as WorkflowTrigger)}
            options={[
              { value: 'Manual', label: 'Manual' },
              { value: 'File Upload', label: 'File Upload' },
              { value: 'New Order', label: 'New Order' },
            ]}
          />

          <Select
            label={mode === 'create' ? 'Initial Status' : 'Status'}
            value={status}
            onChange={(e) => setStatus(e.target.value as WorkflowStatus)}
            options={statusOptions}
          />
        </div>
      </form>
    </Modal>
  )
}
