import { useAccounts, useCategories } from '../api/hooks'
import type { Transaction } from '../api/types'
import { TransactionForm } from './TransactionForm'
import { Loaded, Modal } from './ui'

export function TransactionModal({
  transaction,
  onClose,
}: {
  transaction?: Transaction
  onClose: () => void
}) {
  const accounts = useAccounts()
  const categories = useCategories()
  return (
    <Modal wide title={transaction ? 'Edit transaction' : 'Add transaction'} onClose={onClose}>
      <Loaded query={accounts} height={320}>
        {(accountList) => (
          <Loaded query={categories} height={320}>
            {(categoryList) => (
              <TransactionForm
                accounts={accountList}
                categories={categoryList}
                transaction={transaction}
                onDone={onClose}
              />
            )}
          </Loaded>
        )}
      </Loaded>
    </Modal>
  )
}
