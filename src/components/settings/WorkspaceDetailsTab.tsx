import { useState, type FormEvent } from 'react'
import { Copy, Check, Layers, UserCheck, Calendar, KeyRound } from 'lucide-react'
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
  CardFooter,
} from '../ui/Card'
import { Input } from '../ui/Input'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Alert } from '../ui/Alert'
import {
  INITIAL_WORKSPACE_METADATA,
  type WorkspaceMetadata,
} from '../../data/mockSettings'
import { useWorkspace } from '../../context/workspace-context'

/**
 * Workspace Details tab showing workspace ID, owner, creation date,
 * and an editable workspace name.
 */
export function WorkspaceDetailsTab() {
  const { activeWorkspace } = useWorkspace()

  const [savedMeta, setSavedMeta] = useState<WorkspaceMetadata>({
    ...INITIAL_WORKSPACE_METADATA,
    workspaceName: activeWorkspace.name,
  })
  const [workspaceName, setWorkspaceName] = useState(activeWorkspace.name)
  const [nameError, setNameError] = useState<string | undefined>()
  const [isSaving, setIsSaving] = useState(false)
  const [copiedId, setCopiedId] = useState(false)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const isDirty = workspaceName.trim() !== savedMeta.workspaceName

  const handleCopyId = () => {
    navigator.clipboard?.writeText(savedMeta.workspaceId).catch(() => {})
    setCopiedId(true)
    window.setTimeout(() => setCopiedId(false), 1800)
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSuccessMsg(null)

    const trimmed = workspaceName.trim()
    if (trimmed.length < 2) {
      setNameError('Workspace name must be at least 2 characters.')
      return
    }

    setNameError(undefined)
    setIsSaving(true)

    window.setTimeout(() => {
      setIsSaving(false)
      setSavedMeta((prev) => ({ ...prev, workspaceName: trimmed }))
      setSuccessMsg(`Workspace renamed to "${trimmed}" (frontend demo).`)
    }, 450)
  }

  const handleCancel = () => {
    setWorkspaceName(savedMeta.workspaceName)
    setNameError(undefined)
    setSuccessMsg(null)
  }

  return (
    <Card className="rounded-2xl border-slate-200/90 shadow-2xs">
      <CardHeader className="flex-row items-center justify-between gap-3">
        <div>
          <CardTitle>Workspace Details</CardTitle>
          <CardDescription>
            Core tenant identifiers, ownership metadata, and workspace naming.
          </CardDescription>
        </div>
        <Badge variant="brand" dot>
          {activeWorkspace.plan} · {activeWorkspace.region}
        </Badge>
      </CardHeader>

      <form onSubmit={handleSubmit} noValidate>
        <CardContent className="space-y-6">
          {successMsg && (
            <Alert variant="success" onDismiss={() => setSuccessMsg(null)}>
              {successMsg}
            </Alert>
          )}

          <Input
            label="Workspace name"
            value={workspaceName}
            onChange={(e) => {
              setWorkspaceName(e.target.value)
              if (nameError) setNameError(undefined)
              if (successMsg) setSuccessMsg(null)
            }}
            error={nameError}
            leftIcon={<Layers className="h-4 w-4" />}
            hint="Displayed in the top navigation workspace selector and sidebar."
            required
          />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {/* Workspace ID */}
            <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
                  <KeyRound className="h-3.5 w-3.5 text-brand-600" />
                  Workspace ID
                </span>
                <button
                  type="button"
                  onClick={handleCopyId}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  {copiedId ? (
                    <>
                      <Check className="h-3 w-3 text-emerald-600" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3 w-3" />
                      Copy
                    </>
                  )}
                </button>
              </div>
              <p className="mt-2 font-mono text-sm font-semibold text-navy-900">
                {savedMeta.workspaceId}
              </p>
            </div>

            {/* Workspace Creation Date */}
            <div className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4">
              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <Calendar className="h-3.5 w-3.5 text-brand-600" />
                Workspace Creation Date
              </span>
              <p className="mt-2 text-sm font-semibold text-navy-900">
                {savedMeta.createdAt}
              </p>
            </div>

            {/* Workspace Owner */}
            <div className="sm:col-span-2 rounded-xl border border-slate-200/90 bg-slate-50/70 p-4 flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-xs font-semibold text-white">
                  AM
                </div>
                <div>
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
                    <UserCheck className="h-3.5 w-3.5 text-brand-600" />
                    Workspace Owner
                  </span>
                  <p className="text-sm font-semibold text-navy-900">
                    {savedMeta.ownerName}{' '}
                    <span className="font-normal text-slate-500">
                      ({savedMeta.ownerEmail})
                    </span>
                  </p>
                </div>
              </div>
              <Badge variant="neutral">Primary Owner</Badge>
            </div>
          </div>
        </CardContent>

        <CardFooter className="justify-end gap-2.5">
          <Button
            type="button"
            variant="outline"
            onClick={handleCancel}
            disabled={!isDirty || isSaving}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            isLoading={isSaving}
            loadingText="Updating..."
            disabled={!isDirty && !isSaving}
          >
            Save Changes
          </Button>
        </CardFooter>
      </form>
    </Card>
  )
}
