import { useState, type FormEvent } from 'react'
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
  CardFooter,
} from '../ui/Card'
import { Select } from '../ui/Select'
import { Switch } from '../ui/Switch'
import { Button } from '../ui/Button'
import { Alert } from '../ui/Alert'
import {
  DATE_FORMAT_OPTIONS,
  DEFAULT_PREFERENCES,
  TIMEZONE_OPTIONS,
  type WorkspacePreferencesData,
} from '../../data/mockSettings'

/**
 * Preferences tab featuring time zone, date format, and notification toggles.
 */
export function PreferencesTab() {
  const [saved, setSaved] = useState<WorkspacePreferencesData>(DEFAULT_PREFERENCES)
  const [draft, setDraft] = useState<WorkspacePreferencesData>(DEFAULT_PREFERENCES)
  const [isSaving, setIsSaving] = useState(false)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const isDirty = JSON.stringify(draft) !== JSON.stringify(saved)

  const updatePref = <K extends keyof WorkspacePreferencesData>(
    key: K,
    value: WorkspacePreferencesData[K],
  ) => {
    setDraft((prev) => ({ ...prev, [key]: value }))
    if (successMsg) setSuccessMsg(null)
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setIsSaving(true)
    setSuccessMsg(null)

    window.setTimeout(() => {
      setIsSaving(false)
      setSaved(draft)
      setSuccessMsg('Workspace preferences saved locally for this session.')
    }, 450)
  }

  const handleResetDefaults = () => {
    setDraft(DEFAULT_PREFERENCES)
    setSuccessMsg(null)
  }

  return (
    <Card className="rounded-2xl border-slate-200/90 shadow-2xs">
      <CardHeader>
        <CardTitle>Regional &amp; Notification Preferences</CardTitle>
        <CardDescription>
          Configure time display conventions and operational alert channels.
        </CardDescription>
      </CardHeader>

      <form onSubmit={handleSave}>
        <CardContent className="space-y-6">
          {successMsg && (
            <Alert variant="success" onDismiss={() => setSuccessMsg(null)}>
              {successMsg}
            </Alert>
          )}

          {/* Localization Selectors */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Select
              label="Time zone"
              value={draft.timezone}
              onChange={(e) => updatePref('timezone', e.target.value)}
              options={TIMEZONE_OPTIONS}
              hint="Applied to scheduled workflow triggers and execution timestamps."
            />

            <Select
              label="Date format"
              value={draft.dateFormat}
              onChange={(e) => updatePref('dateFormat', e.target.value)}
              options={DATE_FORMAT_OPTIONS}
              hint="Used across Upload History and Execution History tables."
            />
          </div>

          {/* Notification Toggles */}
          <div className="border-t border-slate-100 pt-5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Notification Channels
            </h3>
            <div className="divide-y divide-slate-100">
              <Switch
                label="Email notifications"
                description="Receive daily operational summaries, member invite updates, and workspace reports by email."
                checked={draft.emailNotifications}
                onChange={(val) => updatePref('emailNotifications', val)}
              />
              <Switch
                label="Workflow notifications"
                description="Display real-time completion alerts when scheduled pipelines or spreadsheet uploads finish."
                checked={draft.workflowNotifications}
                onChange={(val) => updatePref('workflowNotifications', val)}
              />
              <Switch
                label="Failure alerts"
                description="Send immediate high-priority alerts whenever a workflow run fails or schema validation aborts."
                checked={draft.failureAlerts}
                onChange={(val) => updatePref('failureAlerts', val)}
              />
            </div>
          </div>
        </CardContent>

        <CardFooter className="justify-between gap-2.5 flex-wrap">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleResetDefaults}
            disabled={isSaving}
          >
            Reset to Defaults
          </Button>
          <div className="flex items-center gap-2.5">
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setDraft(saved)
                setSuccessMsg(null)
              }}
              disabled={!isDirty || isSaving}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              isLoading={isSaving}
              loadingText="Saving..."
              disabled={!isDirty && !isSaving}
            >
              Save Preferences
            </Button>
          </div>
        </CardFooter>
      </form>
    </Card>
  )
}
