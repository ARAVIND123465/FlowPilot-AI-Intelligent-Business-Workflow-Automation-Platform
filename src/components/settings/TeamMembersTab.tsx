import { useMemo, useState, type FormEvent } from 'react'
import {
  Search,
  UserPlus,
  Trash2,
  Mail,
  User,
  RotateCw,
  ShieldAlert,
} from 'lucide-react'
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from '../ui/Card'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Modal } from '../ui/Modal'
import { Alert } from '../ui/Alert'
import { EmptyState } from '../ui/EmptyState'
import { Skeleton } from '../ui/Skeleton'
import {
  MOCK_TEAM_MEMBERS,
  type TeamMemberRecord,
  type TeamMemberRole,
} from '../../data/mockSettings'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function getInitials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}

/**
 * Team Members tab with searchable directory, role management,
 * Invite Member modal, and Remove Member confirmation dialog.
 */
export function TeamMembersTab() {
  const [members, setMembers] = useState<TeamMemberRecord[]>(MOCK_TEAM_MEMBERS)
  const [searchQuery, setSearchQuery] = useState('')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [banner, setBanner] = useState<{
    variant: 'success' | 'info'
    text: string
  } | null>(null)

  // Invite Member modal state
  const [isInviteOpen, setIsInviteOpen] = useState(false)
  const [inviteName, setInviteName] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState<TeamMemberRole>('Member')
  const [inviteErrors, setInviteErrors] = useState<{
    name?: string
    email?: string
  }>({})
  const [isInviting, setIsInviting] = useState(false)

  // Remove Member confirmation dialog state
  const [memberToRemove, setMemberToRemove] = useState<TeamMemberRecord | null>(
    null,
  )

  const filteredMembers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    if (!q) return members
    return members.filter(
      (m) =>
        m.name.toLowerCase().includes(q) ||
        m.email.toLowerCase().includes(q) ||
        m.role.toLowerCase().includes(q),
    )
  }, [members, searchQuery])

  const handleOpenInvite = () => {
    setInviteName('')
    setInviteEmail('')
    setInviteRole('Member')
    setInviteErrors({})
    setIsInviteOpen(true)
  }

  const handleInviteSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const nextErrors: { name?: string; email?: string } = {}
    const trimmedName = inviteName.trim()
    const trimmedEmail = inviteEmail.trim()

    if (trimmedName.length < 2) {
      nextErrors.name = 'Member name must be at least 2 characters.'
    }

    if (!trimmedEmail) {
      nextErrors.email = 'Business email is required.'
    } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
      nextErrors.email = 'Enter a valid email address.'
    } else if (
      members.some((m) => m.email.toLowerCase() === trimmedEmail.toLowerCase())
    ) {
      nextErrors.email = 'This user is already a member of the workspace.'
    }

    setInviteErrors(nextErrors)
    if (Object.keys(nextErrors).length > 0) return

    setIsInviting(true)
    window.setTimeout(() => {
      setIsInviting(false)
      const newMember: TeamMemberRecord = {
        id: `mem-${Date.now()}`,
        name: trimmedName,
        email: trimmedEmail,
        role: inviteRole,
        status: 'Invited',
      }
      setMembers((prev) => [newMember, ...prev])
      setIsInviteOpen(false)
      setBanner({
        variant: 'success',
        text: `Invitation sent to ${trimmedName} (${trimmedEmail}) as ${inviteRole}.`,
      })
    }, 450)
  }

  const handleRoleChange = (memberId: string, nextRole: TeamMemberRole) => {
    setMembers((prev) =>
      prev.map((m) => (m.id === memberId ? { ...m, role: nextRole } : m)),
    )
    setBanner({
      variant: 'info',
      text: `Member permissions updated to ${nextRole}.`,
    })
  }

  const handleConfirmRemove = () => {
    if (!memberToRemove) return
    const removed = memberToRemove
    setMembers((prev) => prev.filter((m) => m.id !== removed.id))
    setMemberToRemove(null)
    setBanner({
      variant: 'info',
      text: `${removed.name} has been removed from the workspace.`,
    })
  }

  const handleRefresh = () => {
    setIsRefreshing(true)
    window.setTimeout(() => setIsRefreshing(false), 450)
  }

  return (
    <>
      <Card className="rounded-2xl border-slate-200/90 shadow-2xs overflow-hidden">
        <CardHeader className="flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Team Members</CardTitle>
            <CardDescription>
              Invite colleagues and manage workspace roles ({members.length} total).
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search members..."
                aria-label="Search team members"
                className="h-9 w-48 sm:w-56 rounded-lg border border-slate-200 bg-slate-50/70 pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:bg-white focus:outline-none"
              />
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleRefresh}
              isLoading={isRefreshing}
              leftIcon={<RotateCw className="h-3.5 w-3.5" />}
            >
              Refresh
            </Button>

            <Button
              type="button"
              size="sm"
              onClick={handleOpenInvite}
              leftIcon={<UserPlus className="h-3.5 w-3.5" />}
            >
              Invite Member
            </Button>
          </div>
        </CardHeader>

        {banner && (
          <div className="px-6 pt-4">
            <Alert variant={banner.variant} onDismiss={() => setBanner(null)}>
              {banner.text}
            </Alert>
          </div>
        )}

        <CardContent className="p-0 pt-2">
          {isRefreshing ? (
            <div className="p-6 space-y-3">
              {[1, 2, 3, 4].map((row) => (
                <div key={row} className="flex items-center justify-between gap-4">
                  <Skeleton className="h-5 w-44" />
                  <Skeleton className="h-5 w-48" />
                  <Skeleton className="h-5 w-20" />
                  <Skeleton className="h-5 w-16" />
                </div>
              ))}
            </div>
          ) : filteredMembers.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No team members found"
                description="No workspace members match your search query. Clear the search or invite a new member."
                action={
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSearchQuery('')}
                  >
                    Clear search
                  </Button>
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    <th className="py-3 pl-6 pr-3">Member Name</th>
                    <th className="py-3 px-3">Email</th>
                    <th className="py-3 px-3">Role</th>
                    <th className="py-3 px-3">Status</th>
                    <th className="py-3 pl-3 pr-6 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {filteredMembers.map((member) => (
                    <tr
                      key={member.id}
                      className="transition-colors hover:bg-slate-50/80"
                    >
                      <td className="py-3.5 pl-6 pr-3 whitespace-nowrap">
                        <div className="flex items-center gap-3">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700 ring-1 ring-brand-200/80">
                            {getInitials(member.name)}
                          </div>
                          <div>
                            <p className="font-semibold text-navy-900">
                              {member.name}
                            </p>
                            {member.isPrimaryOwner && (
                              <p className="text-[11px] text-slate-400">
                                Workspace Owner
                              </p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-3 text-slate-600 whitespace-nowrap">
                        {member.email}
                      </td>
                      <td className="py-3.5 px-3 whitespace-nowrap">
                        {member.isPrimaryOwner ? (
                          <Badge variant="brand">{member.role}</Badge>
                        ) : (
                          <select
                            aria-label={`Change role for ${member.name}`}
                            value={member.role}
                            onChange={(e) =>
                              handleRoleChange(
                                member.id,
                                e.target.value as TeamMemberRole,
                              )
                            }
                            className="h-7 rounded-md border border-slate-200 bg-white px-2 text-xs font-medium text-slate-700 focus:border-brand-500 focus:outline-none cursor-pointer"
                          >
                            <option value="Admin">Admin</option>
                            <option value="Member">Member</option>
                          </select>
                        )}
                      </td>
                      <td className="py-3.5 px-3 whitespace-nowrap">
                        <Badge
                          variant={member.status === 'Active' ? 'success' : 'warning'}
                          dot
                        >
                          {member.status}
                        </Badge>
                      </td>
                      <td className="py-3.5 pl-3 pr-6 text-right whitespace-nowrap">
                        {member.isPrimaryOwner ? (
                          <span className="text-[11px] text-slate-400">Protected</span>
                        ) : (
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            onClick={() => setMemberToRemove(member)}
                            aria-label={`Remove ${member.name}`}
                            leftIcon={
                              <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                            }
                            className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
                          >
                            Remove
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Invite Member Modal */}
      <Modal
        isOpen={isInviteOpen}
        onClose={() => setIsInviteOpen(false)}
        title="Invite Team Member"
        description="Send a workspace invitation with role-based access permissions."
        size="sm"
        footer={
          <>
            <Button
              variant="outline"
              onClick={() => setIsInviteOpen(false)}
              disabled={isInviting}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              form="invite-member-form"
              isLoading={isInviting}
              loadingText="Sending invite..."
            >
              Send Invitation
            </Button>
          </>
        }
      >
        <form
          id="invite-member-form"
          onSubmit={handleInviteSubmit}
          noValidate
          className="space-y-4"
        >
          <Input
            label="Full Name"
            placeholder="Jordan Vance"
            value={inviteName}
            onChange={(e) => {
              setInviteName(e.target.value)
              if (inviteErrors.name) {
                setInviteErrors((prev) => ({ ...prev, name: undefined }))
              }
            }}
            error={inviteErrors.name}
            leftIcon={<User className="h-4 w-4" />}
            required
          />

          <Input
            label="Business Email"
            type="email"
            placeholder="colleague@company.com"
            value={inviteEmail}
            onChange={(e) => {
              setInviteEmail(e.target.value)
              if (inviteErrors.email) {
                setInviteErrors((prev) => ({ ...prev, email: undefined }))
              }
            }}
            error={inviteErrors.email}
            leftIcon={<Mail className="h-4 w-4" />}
            required
          />

          <Select
            label="Workspace Role"
            value={inviteRole}
            onChange={(e) => setInviteRole(e.target.value as TeamMemberRole)}
            options={[
              { value: 'Admin', label: 'Admin — Full workflow & member management' },
              { value: 'Member', label: 'Member — Run workflows & upload datasets' },
            ]}
          />
        </form>
      </Modal>

      {/* Remove Member Confirmation Dialog */}
      <Modal
        isOpen={Boolean(memberToRemove)}
        onClose={() => setMemberToRemove(null)}
        title="Remove Workspace Member"
        description="This action revokes workspace access immediately."
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setMemberToRemove(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={handleConfirmRemove}>
              Confirm Remove
            </Button>
          </>
        }
      >
        {memberToRemove && (
          <div className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-900">
            <ShieldAlert className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">
                Remove {memberToRemove.name} from this workspace?
              </p>
              <p className="mt-1 text-rose-800/90 leading-relaxed">
                <strong>{memberToRemove.email}</strong> ({memberToRemove.role}) will
                no longer be able to access workflows, uploaded datasets, or
                execution logs.
              </p>
            </div>
          </div>
        )}
      </Modal>
    </>
  )
}
